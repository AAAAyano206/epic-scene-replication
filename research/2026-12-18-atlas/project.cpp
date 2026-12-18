// Deterministic perspective projection and front-to-back Gaussian compositing.
// Input is Blender's imported SPZ attributes (float, in world space).
#include <Eigen/Dense>
#include <Eigen/Geometry>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <vector>
using namespace Eigen;
using namespace std;
constexpr int width = 1280, height = 720;
struct Point {
  float xyz[3], scale[3], quat[4], base[4];
};
struct Visible {
  float depth;
  int index;
};
struct Pixel {
  float rgb[3] = {};
  float transmission = 1;
};
int main(int argc, char **argv) {
  if (argc != 2)
    return 1;
  ifstream file(argv[1], ios::binary | ios::ate);
  if (!file || file.tellg() % sizeof(Point) != 0)
    return 2;
  vector<Point> points(file.tellg() / sizeof(Point));
  file.seekg(0);
  if (!file.read(reinterpret_cast<char *>(points.data()),
                 points.size() * sizeof(Point)))
    return 3;
  float focal;
  while (cin >> focal) {
    Matrix3f cam;
    Vector3f center;
    for (int j = 0; j < 3; ++j) {
      for (int k = 0; k < 3; ++k)
        cin >> cam(j, k);
      cin >> center(j);
    }
    if (!cin)
      return 4;
    Matrix3f view = cam.transpose();
    vector<Visible> visible;
    for (int i = 0; i < (int)points.size(); i++) {
      auto &p = points[i];
      Vector3f xyz = view * (Map<Vector3f>(p.xyz) - center);
      float z = xyz.z();
      if (z < 0.2f || abs(xyz.x()) * focal > z * 768 ||
          abs(xyz.y()) * focal > z * 488)
        continue;
      visible.push_back({z, i});
    }
    sort(visible.begin(), visible.end(),
         [](auto a, auto b) { return a.depth < b.depth; });
    vector<Pixel> pixels(width * height);
    for (auto v : visible) {
      auto &p = points[v.index];
      Vector3f xyz = view * (Map<Vector3f>(p.xyz) - center);
      float s = focal / v.depth, x = xyz.x() * s + 639.5f,
            y = xyz.y() * s + 359.5f;
      Quaternionf q(p.quat[0], p.quat[1], p.quat[2], p.quat[3]);
      Matrix<float, 2, 3> J;
      J << s, 0, -s * xyz.x() / v.depth, 0, s, -s * xyz.y() / v.depth;
      Matrix<float, 2, 3> M = J * view * q.normalized().toRotationMatrix() *
                              Map<Vector3f>(p.scale).asDiagonal();
      Matrix2f cov = M * M.transpose() + 0.3f * Matrix2f::Identity();
      Matrix2f A = -0.5f * cov.inverse();
      float dx = 3.3f * sqrt(cov(0, 0)), dy = 3.3f * sqrt(cov(1, 1));
      int l = max(0, (int)ceil(x - dx)), r = min(width - 1, (int)floor(x + dx));
      int t = max(0, (int)ceil(y - dy)),
          b = min(height - 1, (int)floor(y + dy));
      float col[3];
      for (int c = 0; c < 3; c++)
        col[c] = 0.5f + 0.28209479f * p.base[c];
      for (int j = t; j <= b; j++) {
        float dv = j - y, term = A(1, 1) * dv * dv, cross = 2 * dv * A(0, 1);
        for (int i = l; i <= r; i++) {
          auto &pix = pixels[j * width + i];
          if (pix.transmission < 0.001f)
            continue;
          float du = i - x;
          float e = du * (A(0, 0) * du + cross) + term;
          if (e < -5.5f)
            continue;
          float a = min(0.99f, p.base[3] * expf(e));
          float wt = pix.transmission * a;
          for (int c = 0; c < 3; c++)
            pix.rgb[c] += wt * col[c];
          pix.transmission *= 1 - a;
        }
      }
    }
    vector<unsigned char> rgba(width * height * 4);
    int offset = 0;
    for (auto &pix : pixels) {
      float alpha = 1 - pix.transmission;
      for (int c = 0; c < 3; c++)
        rgba[offset++] =
            clamp(pix.rgb[c] / max(1e-6f, alpha), 0.f, 1.f) * 255 + 0.5f;
      rgba[offset++] = alpha * 255 + 0.5f;
    }
    if (fwrite(rgba.data(), 1, rgba.size(), stdout) != rgba.size())
      return 5;
    fflush(stdout);
  }
}
