// CPU reference renderer for standard 3D Gaussian Splatting PLY attributes.
//
// The public ABI is intentionally small so Python can load this file as a
// dylib with ctypes. The implementation uses tiled front-to-back compositing
// and bounds its worker count because the target laptop has limited memory.

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <limits>
#include <new>
#include <thread>
#include <vector>

namespace {

constexpr float kC0 = 0.28209479177387814f;
constexpr float kC1 = 0.4886025119029199f;
constexpr float kC2[] = {1.0925484305920792f, -1.0925484305920792f,
                         0.31539156525252005f, -1.0925484305920792f,
                         0.5462742152960396f};
constexpr float kC3[] = {-0.5900435899266435f, 2.890611442640554f,
                         -0.4570457994644658f, 0.3731763325901154f,
                         -0.4570457994644658f, 1.445305721320277f,
                         -0.5900435899266435f};
constexpr int kTile = 16;
constexpr int kMaximumSplats = 3000000;
// Keep direct-render reference behavior unless testing a separate build
// whose sampling scale is chosen to match the output-space filter radius.
#ifndef SPLAT_FILTER_VARIANCE
#define SPLAT_FILTER_VARIANCE 0.3f
#endif
constexpr float kFilterVariance = SPLAT_FILTER_VARIANCE;
static_assert(kFilterVariance > 0 && kFilterVariance <= 1);

struct Projected {
  float x, y, z;
  float inv00, inv01, inv11;
  float opacity;
  float red, green, blue;
  float motion_x, motion_y;
  int x0, x1, y0, y1;
};

inline bool finite(float x) { return std::isfinite(x); }
inline float clamp01(float x) { return std::max(0.0f, std::min(1.0f, x)); }

void quaternion_rotation(const float* qin, float r[9]) {
  float w = qin[0], x = qin[1], y = qin[2], z = qin[3];
  const float norm = std::sqrt(w * w + x * x + y * y + z * z);
  if (!(norm > 1e-12f) || !finite(norm)) {
    w = 1.0f;
    x = y = z = 0.0f;
  } else {
    w /= norm;
    x /= norm;
    y /= norm;
    z /= norm;
  }
  r[0] = 1.0f - 2.0f * (y * y + z * z);
  r[1] = 2.0f * (x * y - w * z);
  r[2] = 2.0f * (x * z + w * y);
  r[3] = 2.0f * (x * y + w * z);
  r[4] = 1.0f - 2.0f * (x * x + z * z);
  r[5] = 2.0f * (y * z - w * x);
  r[6] = 2.0f * (x * z - w * y);
  r[7] = 2.0f * (y * z + w * x);
  r[8] = 1.0f - 2.0f * (x * x + y * y);
}

// Evaluate the real SH basis in the coefficient order used by the reference
// Gaussian Splatting implementation. `direction` points camera -> splat.
void sh_color(const float* row, int degree, const float direction[3],
              float color[3]) {
  float basis[16] = {};
  const float x = direction[0], y = direction[1], z = direction[2];
  basis[0] = kC0;
  if (degree >= 1) {
    basis[1] = -kC1 * y;
    basis[2] = kC1 * z;
    basis[3] = -kC1 * x;
  }
  if (degree >= 2) {
    basis[4] = kC2[0] * x * y;
    basis[5] = kC2[1] * y * z;
    basis[6] = kC2[2] * (2.0f * z * z - x * x - y * y);
    basis[7] = kC2[3] * x * z;
    basis[8] = kC2[4] * (x * x - y * y);
  }
  if (degree >= 3) {
    basis[9] = kC3[0] * y * (3.0f * x * x - y * y);
    basis[10] = kC3[1] * x * y * z;
    basis[11] = kC3[2] * y * (4.0f * z * z - x * x - y * y);
    basis[12] = kC3[3] * z * (2.0f * z * z - 3.0f * x * x - 3.0f * y * y);
    basis[13] = kC3[4] * x * (4.0f * z * z - x * x - y * y);
    basis[14] = kC3[5] * z * (x * x - y * y);
    basis[15] = kC3[6] * x * (x * x - 3.0f * y * y);
  }
  for (int channel = 0; channel < 3; ++channel) {
    float value = 0.5f + basis[0] * row[11 + channel];
    for (int coefficient = 1; coefficient < (degree + 1) * (degree + 1);
         ++coefficient) {
      value += basis[coefficient] * row[14 + (coefficient - 1) * 3 + channel];
    }
    color[channel] = clamp01(value);
  }
}

bool project(const float* row, int stride, int width, int height,
             const float* camera, Projected& out) {
  const float* view = camera;
  const float fx = camera[12], fy = camera[13];
  const float cx = camera[14], cy = camera[15];
  const float near_plane = camera[16], far_plane = camera[17];

  const float wx = row[0], wy = row[1], wz = row[2];
  const float px = view[0] * wx + view[1] * wy + view[2] * wz + view[3];
  const float py = view[4] * wx + view[5] * wy + view[6] * wz + view[7];
  const float pz = view[8] * wx + view[9] * wy + view[10] * wz + view[11];
  if (!finite(px) || !finite(py) || !finite(pz) || pz < near_plane ||
      pz > far_plane || !(row[3] > 0.0f)) {
    return false;
  }

  float object_rotation[9];
  quaternion_rotation(row + 7, object_rotation);
  const float scales[3] = {row[4], row[5], row[6]};
  if (!(scales[0] > 0.0f && scales[1] > 0.0f && scales[2] > 0.0f) ||
      !finite(scales[0]) || !finite(scales[1]) || !finite(scales[2])) {
    return false;
  }

  // B = camera rotation * object rotation. Covariance in camera space is
  // B * diag(scale^2) * B^T.
  float b[9];
  for (int i = 0; i < 3; ++i) {
    for (int j = 0; j < 3; ++j) {
      b[i * 3 + j] = view[i * 4] * object_rotation[j] +
                     view[i * 4 + 1] * object_rotation[3 + j] +
                     view[i * 4 + 2] * object_rotation[6 + j];
    }
  }
  float covariance[9];
  for (int i = 0; i < 3; ++i) {
    for (int j = 0; j < 3; ++j) {
      covariance[i * 3 + j] =
          b[i * 3] * b[j * 3] * scales[0] * scales[0] +
          b[i * 3 + 1] * b[j * 3 + 1] * scales[1] * scales[1] +
          b[i * 3 + 2] * b[j * 3 + 2] * scales[2] * scales[2];
    }
  }

  const float inverse_z = 1.0f / pz;
  const float j00 = fx * inverse_z;
  const float j02 = -fx * px * inverse_z * inverse_z;
  const float j11 = fy * inverse_z;
  const float j12 = -fy * py * inverse_z * inverse_z;
  // A 0.3-pixel variance is the low-pass term from the reference renderer.
  float c00 = j00 * j00 * covariance[0] + 2.0f * j00 * j02 * covariance[2] +
              j02 * j02 * covariance[8] + kFilterVariance;
  float c01 = j00 * j11 * covariance[1] + j00 * j12 * covariance[2] +
              j02 * j11 * covariance[5] + j02 * j12 * covariance[8];
  float c11 = j11 * j11 * covariance[4] + 2.0f * j11 * j12 * covariance[5] +
              j12 * j12 * covariance[8] + kFilterVariance;
  const float determinant = c00 * c11 - c01 * c01;
  if (!(determinant > 1e-10f) || !finite(determinant)) return false;

  const float trace_half = 0.5f * (c00 + c11);
  const float root = std::sqrt(std::max(0.0f, trace_half * trace_half - determinant));
  const float radius = 3.0f * std::sqrt(std::max(trace_half + root, 0.0f));
  if (!(radius > 0.0f) || !finite(radius)) return false;

  out.x = fx * px * inverse_z + cx;
  out.y = fy * py * inverse_z + cy;
  out.z = pz;
  out.x0 = std::max(0, static_cast<int>(std::floor(out.x - radius)));
  out.x1 = std::min(width, static_cast<int>(std::ceil(out.x + radius + 1.0f)));
  out.y0 = std::max(0, static_cast<int>(std::floor(out.y - radius)));
  out.y1 = std::min(height, static_cast<int>(std::ceil(out.y + radius + 1.0f)));
  if (out.x0 >= out.x1 || out.y0 >= out.y1) return false;
  out.inv00 = c11 / determinant;
  out.inv01 = -c01 / determinant;
  out.inv11 = c00 / determinant;

  // Camera center in world coordinates is -R^T t. The direction can be
  // formed equivalently by normalizing the camera-space point and applying
  // R^T. This also tolerates an ordinary rigid world-to-camera transform.
  const float camera_length = std::sqrt(px * px + py * py + pz * pz);
  float direction[3] = {
      (view[0] * px + view[4] * py + view[8] * pz) / camera_length,
      (view[1] * px + view[5] * py + view[9] * pz) / camera_length,
      (view[2] * px + view[6] * py + view[10] * pz) / camera_length};
  const int degree = stride == 14 ? 0 : stride == 23 ? 1 : stride == 38 ? 2 : 3;
  float color[3];
  sh_color(row, degree, direction, color);
  out.opacity = clamp01(row[3]);
  out.red = color[0];
  out.green = color[1];
  out.blue = color[2];
  return true;
}

}  // namespace

// The optional temporal pass returns the motion and metric depth of the
// strongest visible contributor. An alpha average across a silhouette would
// attach moving paint and the static background to the same invalid velocity.
static int raster(int n, int stride, const float* data, int width, int height,
                  const float* camera, float* output, const float* previous,
                  const float* old_camera, float jitter_x, float jitter_y,
                  float* flow) {
  if (!data || !camera || !output || n < 0) return -1;
  if (!(stride == 14 || stride == 23 || stride == 38 || stride == 59)) return -2;
  if (n > kMaximumSplats) return -3;
  if (width <= 0 || height <= 0 || width > 16384 || height > 16384) return -4;
  if (!(finite(camera[12]) && finite(camera[13]) && camera[12] > 0.0f &&
        camera[13] > 0.0f && camera[16] > 0.0f && camera[17] > camera[16])) {
    return -5;
  }
  for (int i = 0; i < 18; ++i) {
    if (!finite(camera[i])) return -5;
  }
  try {
    std::fill(output, output + static_cast<size_t>(width) * height * 5, 0.0f);
    std::vector<Projected> projected;
    projected.reserve(n);
    for (int i = 0; i < n; ++i) {
      Projected item{};
      if (project(data + static_cast<size_t>(i) * stride, stride, width, height,
                  camera, item)) {
        if (flow) {
          const float* p = previous + 3 * i;
          auto view = [p, old_camera](int j) {
            return old_camera[j] * p[0] + old_camera[j+1] * p[1] +
                   old_camera[j+2] * p[2] + old_camera[j+3];
          };
          const float z = view(8);
          if (z > old_camera[16] && z < old_camera[17]) {
            // Jitter is a sample offset. The projected image moved by -jitter.
            item.motion_x = old_camera[12] * view(0) / z + old_camera[14] -
                            (item.x + jitter_x);
            item.motion_y = old_camera[13] * view(4) / z + old_camera[15] -
                            (item.y + jitter_y);
          }
        }
        projected.push_back(item);
      }
    }
    std::stable_sort(projected.begin(), projected.end(),
                     [](const Projected& a, const Projected& b) { return a.z < b.z; });

    const int tiles_x = (width + kTile - 1) / kTile;
    const int tiles_y = (height + kTile - 1) / kTile;
    std::vector<std::vector<uint32_t>> bins(static_cast<size_t>(tiles_x) * tiles_y);
    std::vector<uint32_t> broad;
    for (uint32_t i = 0; i < projected.size(); ++i) {
      const Projected& p = projected[i];
      const int tx0 = p.x0 / kTile, tx1 = (p.x1 - 1) / kTile;
      const int ty0 = p.y0 / kTile, ty1 = (p.y1 - 1) / kTile;
      // A screen-filling Gaussian is cheaper to keep once and merge into each
      // tile's already depth-sorted list than to duplicate thousands of refs.
      if ((tx1 - tx0 + 1) * (ty1 - ty0 + 1) > 1536) {
        broad.push_back(i);
        continue;
      }
      for (int ty = ty0; ty <= ty1; ++ty) {
        for (int tx = tx0; tx <= tx1; ++tx) bins[ty * tiles_x + tx].push_back(i);
      }
    }

    std::atomic<int> next_tile{0};
    const unsigned available = std::max(1u, std::thread::hardware_concurrency());
    const int workers = std::min(6, std::min(static_cast<int>(available), tiles_x * tiles_y));
    auto render_tiles = [&]() {
      while (true) {
        const int tile = next_tile.fetch_add(1, std::memory_order_relaxed);
        if (tile >= tiles_x * tiles_y) break;
        const int tx = tile % tiles_x, ty = tile / tiles_x;
        const int x0 = tx * kTile, x1 = std::min(width, x0 + kTile);
        const int y0 = ty * kTile, y1 = std::min(height, y0 + kTile);
        for (int y = y0; y < y1; ++y) {
          for (int x = x0; x < x1; ++x) {
            float transmittance = 1.0f;
            float dominant = 0.0f, mx = 0.0f, my = 0.0f, z = camera[17];
            float red = 0.0f, green = 0.0f, blue = 0.0f, depth_sum = 0.0f;
            const auto& local = bins[tile];
            size_t local_cursor = 0, broad_cursor = 0;
            while (local_cursor < local.size() || broad_cursor < broad.size()) {
              uint32_t index;
              if (broad_cursor >= broad.size() ||
                  (local_cursor < local.size() && local[local_cursor] < broad[broad_cursor])) {
                index = local[local_cursor++];
              } else {
                index = broad[broad_cursor++];
              }
              const Projected& p = projected[index];
              if (x < p.x0 || x >= p.x1 || y < p.y0 || y >= p.y1) continue;
              const float dx = (x + 0.5f) - p.x;
              const float dy = (y + 0.5f) - p.y;
              const float power = -0.5f *
                  (p.inv00 * dx * dx + 2.0f * p.inv01 * dx * dy + p.inv11 * dy * dy);
              if (power < -4.5f) continue;
              const float gaussian = std::exp(power);
              const float alpha = std::min(0.99f, gaussian * p.opacity);
              if (alpha < 1.0f / 255.0f) continue;
              const float weight = transmittance * alpha;
              if (flow && weight > dominant) {
                dominant = weight;
                mx = p.motion_x;
                my = p.motion_y;
                z = p.z;
              }
              red += weight * p.red;
              green += weight * p.green;
              blue += weight * p.blue;
              depth_sum += weight * p.z;
              transmittance *= 1.0f - alpha;
              if (transmittance < 1.0f / 255.0f) break;
            }
            const float accumulated = 1.0f - transmittance;
            float* pixel = output + (static_cast<size_t>(y) * width + x) * 5;
            pixel[0] = red;
            pixel[1] = green;
            pixel[2] = blue;
            pixel[3] = accumulated;
            pixel[4] = accumulated > 1e-8f ? depth_sum / accumulated : 0.0f;
            if (flow) {
              float* dst = flow + (static_cast<size_t>(y) * width + x) * 3;
              dst[0] = mx;
              dst[1] = my;
              dst[2] = z;
            }
          }
        }
      }
    };
    std::vector<std::thread> threads;
    threads.reserve(std::max(0, workers - 1));
    for (int i = 1; i < workers; ++i) threads.emplace_back(render_tiles);
    render_tiles();
    for (auto& thread : threads) thread.join();
    return 0;
  } catch (const std::bad_alloc&) {
    return -6;
  } catch (...) {
    return -7;
  }
}

extern "C" int draw(int n, int stride, const float* data, int width, int height,
                    const float* camera, float* output) {
  return raster(n, stride, data, width, height, camera, output,
                nullptr, nullptr, 0.0f, 0.0f, nullptr);
}

extern "C" int draw_temporal(int n, int stride, const float* data, int width,
                             int height, const float* camera, float* output,
                             const float* previous, const float* old_camera,
                             float jitter_x, float jitter_y, float* flow) {
  if (!previous || !old_camera || !flow) return -1;
  return raster(n, stride, data, width, height, camera, output,
                previous, old_camera, jitter_x, jitter_y, flow);
}

// Resolve SH in the local frame before applying a moving actor pose. The
// resulting SH0 records can be sorted together with the environment splats.
extern "C" int resolve3(int n, const float *in, const float *eye, float *out){
  if(n<1 || n>3000000 || !in || !eye || !out) return -1;
  for(int i=0;i<n;++i){
    const float* a=in+59*i;
    float *b=out+14*i;
    std::memcpy(b,a,11*sizeof(float));
    float d[3]={a[0]-eye[0],a[1]-eye[1],a[2]-eye[2]},clr[3];
    const float inv=1.0f/std::sqrt(1.e-14f+d[0]*d[0]+d[1]*d[1]+d[2]*d[2]);
    for(float& f:d) f*=inv;
    sh_color(a,3,d,clr);
    for(int k=0;k<3;++k)b[11+k]=(clr[k]-.5f)/kC0;
  }
  return 0;
}
