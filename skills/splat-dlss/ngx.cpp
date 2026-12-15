// Headless Vulkan DLSS-SR runner for controlled 3DGS experiments.
// NVIDIA DLSS SDK headers and libraries are intentionally external inputs.
#include <vulkan/vulkan.h>

#include "nvsdk_ngx_helpers.h"
#include "nvsdk_ngx_helpers_vk.h"

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace fs = std::filesystem;

namespace {

constexpr const char* kProjectId = "3d9f08ce-927b-4635-b89a-5d01e2bd41d7";
constexpr uint32_t kMaxDimension = 16384;
constexpr uint64_t kMaxBytes = 2ULL << 30;

[[noreturn]] void fail(const std::string& message) { throw std::runtime_error(message); }

void vk_check(VkResult result, const char* operation) {
  if (result != VK_SUCCESS) {
    fail(std::string(operation) + " failed with VkResult " + std::to_string(result));
  }
}

void ngx_check(NVSDK_NGX_Result result, const char* operation) {
  if (NVSDK_NGX_FAILED(result)) {
    std::ostringstream stream;
    stream << operation << " failed with NGX result 0x" << std::hex
           << static_cast<uint32_t>(result);
    fail(stream.str());
  }
}

std::string ngx_result(NVSDK_NGX_Result result) {
  std::ostringstream stream;
  stream << "0x" << std::hex << static_cast<uint32_t>(result);
  return stream.str();
}

void NVSDK_CONV log_callback(const char* message, NVSDK_NGX_Logging_Level level,
                             NVSDK_NGX_Feature) {
  std::cerr << "NGX[" << static_cast<int>(level) << "] " << message;
  if (*message && message[std::strlen(message) - 1] != '\n') std::cerr << '\n';
}

uint32_t parse_u32(const char* text, const char* name) {
  std::string value(text);
  size_t used = 0;
  unsigned long long parsed = 0;
  try {
    parsed = std::stoull(value, &used);
  } catch (...) {
    fail(std::string("invalid ") + name + ": " + value);
  }
  if (used != value.size() || parsed > std::numeric_limits<uint32_t>::max())
    fail(std::string("invalid ") + name + ": " + value);
  return static_cast<uint32_t>(parsed);
}

void validate_dimensions(uint32_t width, uint32_t height, const char* label) {
  if (!width || !height || width > kMaxDimension || height > kMaxDimension)
    fail(std::string(label) + " dimensions must be within 1..16384");
}

uint64_t checked_size(uint32_t width, uint32_t height, uint32_t bytes_per_pixel) {
  uint64_t result = static_cast<uint64_t>(width) * height * bytes_per_pixel;
  if (result > kMaxBytes) fail("one resource exceeds the 2 GiB safety limit");
  return result;
}

std::vector<char> read_exact(const fs::path& path, uint64_t expected) {
  std::error_code error;
  uint64_t actual = fs::file_size(path, error);
  if (error) fail("cannot stat " + path.string() + ": " + error.message());
  if (actual != expected)
    fail(path.string() + " has " + std::to_string(actual) + " bytes, expected " +
         std::to_string(expected));
  std::vector<char> bytes(static_cast<size_t>(expected));
  std::ifstream input(path, std::ios::binary);
  if (!input.read(bytes.data(), static_cast<std::streamsize>(bytes.size())))
    fail("cannot read " + path.string());
  return bytes;
}

void write_exact(const fs::path& path, const void* data, uint64_t size) {
  std::ofstream output(path, std::ios::binary | std::ios::trunc);
  if (!output.write(static_cast<const char*>(data), static_cast<std::streamsize>(size)))
    fail("cannot write " + path.string());
}

struct FrameSpec {
  std::string stem;
  float jitter_x = 0;
  float jitter_y = 0;
  bool reset = false;
};

std::vector<FrameSpec> read_manifest(const fs::path& directory) {
  std::ifstream input(directory / "frames.txt");
  if (!input) fail("cannot open " + (directory / "frames.txt").string());
  std::vector<FrameSpec> result;
  std::string line;
  unsigned line_number = 0;
  while (std::getline(input, line)) {
    ++line_number;
    if (line.empty() || line[0] == '#') continue;
    std::istringstream stream(line);
    FrameSpec frame;
    int reset = 0;
    std::string trailing;
    if (!(stream >> frame.stem >> frame.jitter_x >> frame.jitter_y >> reset) ||
        (stream >> trailing) || (reset != 0 && reset != 1))
      fail("invalid frames.txt line " + std::to_string(line_number));
    if (frame.stem.empty() || frame.stem == "." || frame.stem == ".." ||
        frame.stem.find('/') != std::string::npos || frame.stem.find('\\') != std::string::npos)
      fail("unsafe stem on frames.txt line " + std::to_string(line_number));
    frame.reset = reset != 0;
    result.push_back(frame);
  }
  if (result.empty()) fail("frames.txt contains no frames");
  return result;
}

struct Buffer {
  VkDevice device = VK_NULL_HANDLE;
  VkBuffer buffer = VK_NULL_HANDLE;
  VkDeviceMemory memory = VK_NULL_HANDLE;
  VkDeviceSize size = 0;

  Buffer() = default;
  Buffer(const Buffer&) = delete;
  Buffer& operator=(const Buffer&) = delete;
  Buffer(Buffer&& other) noexcept { *this = std::move(other); }
  Buffer& operator=(Buffer&& other) noexcept {
    if (this == &other) return *this;
    release();
    device = other.device;
    buffer = other.buffer;
    memory = other.memory;
    size = other.size;
    other.buffer = VK_NULL_HANDLE;
    other.memory = VK_NULL_HANDLE;
    return *this;
  }
  ~Buffer() { release(); }
  void release() {
    if (buffer) vkDestroyBuffer(device, buffer, nullptr);
    if (memory) vkFreeMemory(device, memory, nullptr);
    buffer = VK_NULL_HANDLE;
    memory = VK_NULL_HANDLE;
  }
};

struct Image {
  VkDevice device = VK_NULL_HANDLE;
  VkImage image = VK_NULL_HANDLE;
  VkImageView view = VK_NULL_HANDLE;
  VkDeviceMemory memory = VK_NULL_HANDLE;
  VkFormat format = VK_FORMAT_UNDEFINED;
  uint32_t width = 0;
  uint32_t height = 0;
  VkImageLayout layout = VK_IMAGE_LAYOUT_UNDEFINED;

  Image() = default;
  Image(const Image&) = delete;
  Image& operator=(const Image&) = delete;
  Image(Image&& other) noexcept { *this = std::move(other); }
  Image& operator=(Image&& other) noexcept {
    if (this == &other) return *this;
    device = other.device;
    image = other.image;
    view = other.view;
    memory = other.memory;
    format = other.format;
    width = other.width;
    height = other.height;
    layout = other.layout;
    other.image = VK_NULL_HANDLE;
    other.view = VK_NULL_HANDLE;
    other.memory = VK_NULL_HANDLE;
    return *this;
  }
  ~Image() {
    if (view) vkDestroyImageView(device, view, nullptr);
    if (image) vkDestroyImage(device, image, nullptr);
    if (memory) vkFreeMemory(device, memory, nullptr);
  }
  NVSDK_NGX_Resource_VK resource(bool writable) const {
    VkImageSubresourceRange range{VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1};
    return NVSDK_NGX_Create_ImageView_Resource_VK(view, image, range, format, width, height,
                                                   writable);
  }
};

struct Context {
  VkInstance instance = VK_NULL_HANDLE;
  VkPhysicalDevice physical = VK_NULL_HANDLE;
  VkDevice device = VK_NULL_HANDLE;
  VkQueue queue = VK_NULL_HANDLE;
  uint32_t queue_family = 0;
  VkCommandPool pool = VK_NULL_HANDLE;
  VkCommandBuffer command = VK_NULL_HANDLE;
  VkFence fence = VK_NULL_HANDLE;
  VkPhysicalDeviceMemoryProperties memory{};
  NVSDK_NGX_Parameter* parameters = nullptr;
  NVSDK_NGX_Handle* feature = nullptr;
  bool ngx_initialized = false;

  Context() = default;
  Context(const Context&) = delete;
  Context& operator=(const Context&) = delete;
  Context(Context&& other) noexcept { *this = std::move(other); }
  Context& operator=(Context&& other) noexcept {
    if (this == &other) return *this;
    instance = other.instance;
    physical = other.physical;
    device = other.device;
    queue = other.queue;
    queue_family = other.queue_family;
    pool = other.pool;
    command = other.command;
    fence = other.fence;
    memory = other.memory;
    parameters = other.parameters;
    feature = other.feature;
    ngx_initialized = other.ngx_initialized;
    other.instance = VK_NULL_HANDLE;
    other.physical = VK_NULL_HANDLE;
    other.device = VK_NULL_HANDLE;
    other.queue = VK_NULL_HANDLE;
    other.pool = VK_NULL_HANDLE;
    other.command = VK_NULL_HANDLE;
    other.fence = VK_NULL_HANDLE;
    other.parameters = nullptr;
    other.feature = nullptr;
    other.ngx_initialized = false;
    return *this;
  }

  ~Context() {
    if (device) vkDeviceWaitIdle(device);
    if (feature) NVSDK_NGX_VULKAN_ReleaseFeature(feature);
    if (parameters) NVSDK_NGX_VULKAN_DestroyParameters(parameters);
    if (ngx_initialized) NVSDK_NGX_VULKAN_Shutdown1(device);
    if (fence) vkDestroyFence(device, fence, nullptr);
    if (pool) vkDestroyCommandPool(device, pool, nullptr);
    if (device) vkDestroyDevice(device, nullptr);
    if (instance) vkDestroyInstance(instance, nullptr);
  }

  uint32_t memory_type(uint32_t bits, VkMemoryPropertyFlags flags) const {
    for (uint32_t i = 0; i < memory.memoryTypeCount; ++i)
      if ((bits & (1u << i)) && (memory.memoryTypes[i].propertyFlags & flags) == flags) return i;
    fail("no compatible Vulkan memory type");
  }

  Buffer make_buffer(VkDeviceSize size, VkBufferUsageFlags usage,
                     VkMemoryPropertyFlags properties) const {
    Buffer result;
    result.device = device;
    result.size = size;
    VkBufferCreateInfo info{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
    info.size = size;
    info.usage = usage;
    info.sharingMode = VK_SHARING_MODE_EXCLUSIVE;
    vk_check(vkCreateBuffer(device, &info, nullptr, &result.buffer), "vkCreateBuffer");
    VkMemoryRequirements needs{};
    vkGetBufferMemoryRequirements(device, result.buffer, &needs);
    VkMemoryAllocateInfo allocation{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
    allocation.allocationSize = needs.size;
    allocation.memoryTypeIndex = memory_type(needs.memoryTypeBits, properties);
    vk_check(vkAllocateMemory(device, &allocation, nullptr, &result.memory), "vkAllocateMemory");
    vk_check(vkBindBufferMemory(device, result.buffer, result.memory, 0), "vkBindBufferMemory");
    return result;
  }

  Image make_image(uint32_t width, uint32_t height, VkFormat format) const {
    Image result;
    result.device = device;
    result.width = width;
    result.height = height;
    result.format = format;
    VkImageCreateInfo info{VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO};
    info.imageType = VK_IMAGE_TYPE_2D;
    info.format = format;
    info.extent = {width, height, 1};
    info.mipLevels = 1;
    info.arrayLayers = 1;
    info.samples = VK_SAMPLE_COUNT_1_BIT;
    info.tiling = VK_IMAGE_TILING_OPTIMAL;
    info.usage = VK_IMAGE_USAGE_SAMPLED_BIT | VK_IMAGE_USAGE_STORAGE_BIT |
                 VK_IMAGE_USAGE_TRANSFER_SRC_BIT | VK_IMAGE_USAGE_TRANSFER_DST_BIT;
    info.sharingMode = VK_SHARING_MODE_EXCLUSIVE;
    info.initialLayout = VK_IMAGE_LAYOUT_UNDEFINED;
    vk_check(vkCreateImage(device, &info, nullptr, &result.image), "vkCreateImage");
    VkMemoryRequirements needs{};
    vkGetImageMemoryRequirements(device, result.image, &needs);
    VkMemoryAllocateInfo allocation{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
    allocation.allocationSize = needs.size;
    allocation.memoryTypeIndex = memory_type(needs.memoryTypeBits, VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT);
    vk_check(vkAllocateMemory(device, &allocation, nullptr, &result.memory), "vkAllocateMemory");
    vk_check(vkBindImageMemory(device, result.image, result.memory, 0), "vkBindImageMemory");
    VkImageViewCreateInfo view{VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO};
    view.image = result.image;
    view.viewType = VK_IMAGE_VIEW_TYPE_2D;
    view.format = format;
    view.subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1};
    vk_check(vkCreateImageView(device, &view, nullptr, &result.view), "vkCreateImageView");
    return result;
  }

  void begin() const {
    vk_check(vkResetFences(device, 1, &fence), "vkResetFences");
    vk_check(vkResetCommandBuffer(command, 0), "vkResetCommandBuffer");
    VkCommandBufferBeginInfo begin{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
    begin.flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;
    vk_check(vkBeginCommandBuffer(command, &begin), "vkBeginCommandBuffer");
  }

  void submit() const {
    vk_check(vkEndCommandBuffer(command), "vkEndCommandBuffer");
    VkSubmitInfo submit{VK_STRUCTURE_TYPE_SUBMIT_INFO};
    submit.commandBufferCount = 1;
    submit.pCommandBuffers = &command;
    vk_check(vkQueueSubmit(queue, 1, &submit, fence), "vkQueueSubmit");
    vk_check(vkWaitForFences(device, 1, &fence, VK_TRUE, UINT64_MAX), "vkWaitForFences");
  }

  void barrier(Image& image, VkImageLayout layout, VkAccessFlags source_access,
               VkAccessFlags destination_access, VkPipelineStageFlags source_stage,
               VkPipelineStageFlags destination_stage) const {
    VkImageMemoryBarrier barrier{VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER};
    barrier.srcAccessMask = source_access;
    barrier.dstAccessMask = destination_access;
    barrier.oldLayout = image.layout;
    barrier.newLayout = layout;
    barrier.srcQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED;
    barrier.dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED;
    barrier.image = image.image;
    barrier.subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1};
    vkCmdPipelineBarrier(command, source_stage, destination_stage, 0, 0, nullptr, 0, nullptr, 1,
                         &barrier);
    image.layout = layout;
  }

  void upload(Image& image, const std::vector<char>& data) const {
    Buffer staging = make_buffer(data.size(), VK_BUFFER_USAGE_TRANSFER_SRC_BIT,
                                 VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT |
                                     VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);
    void* mapped = nullptr;
    vk_check(vkMapMemory(device, staging.memory, 0, staging.size, 0, &mapped), "vkMapMemory");
    std::memcpy(mapped, data.data(), data.size());
    vkUnmapMemory(device, staging.memory);
    begin();
    barrier(image, VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, 0, VK_ACCESS_TRANSFER_WRITE_BIT,
            VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT);
    VkBufferImageCopy region{};
    region.imageSubresource = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1};
    region.imageExtent = {image.width, image.height, 1};
    vkCmdCopyBufferToImage(command, staging.buffer, image.image,
                           VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, 1, &region);
    barrier(image, VK_IMAGE_LAYOUT_GENERAL, VK_ACCESS_TRANSFER_WRITE_BIT,
            VK_ACCESS_SHADER_READ_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT,
            VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT);
    submit();
  }

  std::vector<char> download(Image& image, uint64_t size) const {
    Buffer staging = make_buffer(size, VK_BUFFER_USAGE_TRANSFER_DST_BIT,
                                 VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT |
                                     VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);
    begin();
    barrier(image, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, VK_ACCESS_SHADER_WRITE_BIT,
            VK_ACCESS_TRANSFER_READ_BIT, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,
            VK_PIPELINE_STAGE_TRANSFER_BIT);
    VkBufferImageCopy region{};
    region.imageSubresource = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1};
    region.imageExtent = {image.width, image.height, 1};
    vkCmdCopyImageToBuffer(command, image.image, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,
                           staging.buffer, 1, &region);
    barrier(image, VK_IMAGE_LAYOUT_GENERAL, VK_ACCESS_TRANSFER_READ_BIT,
            VK_ACCESS_SHADER_WRITE_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT,
            VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT);
    submit();
    std::vector<char> result(static_cast<size_t>(size));
    void* mapped = nullptr;
    vk_check(vkMapMemory(device, staging.memory, 0, staging.size, 0, &mapped), "vkMapMemory");
    std::memcpy(result.data(), mapped, result.size());
    vkUnmapMemory(device, staging.memory);
    return result;
  }
};

std::wstring wide_path(const fs::path& path) {
  std::string value = fs::absolute(path).string();
  return std::wstring(value.begin(), value.end());
}

NVSDK_NGX_FeatureCommonInfo common_info(const wchar_t* library_path) {
  static const wchar_t* paths[1];
  paths[0] = library_path;
  NVSDK_NGX_FeatureCommonInfo info{};
  info.PathListInfo.Path = paths;
  info.PathListInfo.Length = 1;
  info.LoggingInfo.LoggingCallback = log_callback;
  info.LoggingInfo.MinimumLoggingLevel = NVSDK_NGX_LOGGING_LEVEL_ON;
  info.LoggingInfo.DisableOtherLoggingSinks = false;
  return info;
}

NVSDK_NGX_FeatureDiscoveryInfo discovery(const wchar_t* data_path,
                                         const NVSDK_NGX_FeatureCommonInfo* common) {
  NVSDK_NGX_FeatureDiscoveryInfo info{};
  info.SDKVersion = NVSDK_NGX_Version_API;
  info.FeatureID = NVSDK_NGX_Feature_SuperSampling;
  info.Identifier.IdentifierType = NVSDK_NGX_Application_Identifier_Type_Project_Id;
  info.Identifier.v.ProjectDesc = {kProjectId, NVSDK_NGX_ENGINE_TYPE_CUSTOM, "1.0"};
  info.ApplicationDataPath = data_path;
  info.FeatureInfo = common;
  return info;
}

Context initialize(uint32_t gpu_index, const fs::path& working_directory) {
  Context context;
  fs::create_directories(working_directory);
  std::wstring data_path = wide_path(working_directory);
  std::wstring library_path = wide_path(fs::current_path() / "rel");
  auto common = common_info(library_path.c_str());
  auto discover = discovery(data_path.c_str(), &common);

  uint32_t instance_extension_count = 0;
  VkExtensionProperties* instance_extensions = nullptr;
  ngx_check(NVSDK_NGX_VULKAN_GetFeatureInstanceExtensionRequirements(
                &discover, &instance_extension_count, &instance_extensions),
            "GetFeatureInstanceExtensionRequirements");
  std::vector<const char*> enabled_instance_extensions;
  for (uint32_t i = 0; i < instance_extension_count; ++i)
    enabled_instance_extensions.push_back(instance_extensions[i].extensionName);
  VkApplicationInfo application{VK_STRUCTURE_TYPE_APPLICATION_INFO};
  application.pApplicationName = "epic-scene-dlss";
  application.applicationVersion = VK_MAKE_VERSION(1, 0, 0);
  application.pEngineName = "epic-scene-splat";
  application.engineVersion = VK_MAKE_VERSION(1, 0, 0);
  application.apiVersion = VK_API_VERSION_1_2;
  VkInstanceCreateInfo create_instance{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
  create_instance.pApplicationInfo = &application;
  create_instance.enabledExtensionCount = enabled_instance_extensions.size();
  create_instance.ppEnabledExtensionNames = enabled_instance_extensions.data();
  vk_check(vkCreateInstance(&create_instance, nullptr, &context.instance), "vkCreateInstance");

  uint32_t physical_count = 0;
  vk_check(vkEnumeratePhysicalDevices(context.instance, &physical_count, nullptr),
           "vkEnumeratePhysicalDevices");
  std::vector<VkPhysicalDevice> physical_devices(physical_count);
  vk_check(vkEnumeratePhysicalDevices(context.instance, &physical_count, physical_devices.data()),
           "vkEnumeratePhysicalDevices");
  std::cout << "vulkan_devices=" << physical_count << '\n';
  for (uint32_t i = 0; i < physical_count; ++i) {
    VkPhysicalDeviceProperties properties{};
    vkGetPhysicalDeviceProperties(physical_devices[i], &properties);
    std::cout << "device[" << i << "]=" << properties.deviceName << " api="
              << VK_VERSION_MAJOR(properties.apiVersion) << '.'
              << VK_VERSION_MINOR(properties.apiVersion) << '\n';
  }
  if (gpu_index >= physical_count) fail("GPU index is outside Vulkan device enumeration");
  context.physical = physical_devices[gpu_index];

  uint32_t queue_count = 0;
  vkGetPhysicalDeviceQueueFamilyProperties(context.physical, &queue_count, nullptr);
  std::vector<VkQueueFamilyProperties> queue_properties(queue_count);
  vkGetPhysicalDeviceQueueFamilyProperties(context.physical, &queue_count,
                                            queue_properties.data());
  bool found_queue = false;
  for (uint32_t i = 0; i < queue_count; ++i) {
    if (queue_properties[i].queueFlags & VK_QUEUE_COMPUTE_BIT) {
      context.queue_family = i;
      found_queue = true;
      break;
    }
  }
  if (!found_queue) fail("selected device has no compute queue");

  uint32_t device_extension_count = 0;
  VkExtensionProperties* device_extensions = nullptr;
  ngx_check(NVSDK_NGX_VULKAN_GetFeatureDeviceExtensionRequirements(
                context.instance, context.physical, &discover, &device_extension_count,
                &device_extensions),
            "GetFeatureDeviceExtensionRequirements");
  uint32_t available_count = 0;
  vk_check(vkEnumerateDeviceExtensionProperties(context.physical, nullptr, &available_count,
                                                 nullptr),
           "vkEnumerateDeviceExtensionProperties");
  std::vector<VkExtensionProperties> available(available_count);
  vk_check(vkEnumerateDeviceExtensionProperties(context.physical, nullptr, &available_count,
                                                 available.data()),
           "vkEnumerateDeviceExtensionProperties");
  std::vector<const char*> enabled_device_extensions;
  for (uint32_t i = 0; i < device_extension_count; ++i) {
    const char* name = device_extensions[i].extensionName;
    if (std::none_of(available.begin(), available.end(),
                     [&](const auto& extension) {
                       return std::strcmp(extension.extensionName, name) == 0;
                     }))
      fail(std::string("required Vulkan device extension is unavailable: ") + name);
    enabled_device_extensions.push_back(name);
  }
  float priority = 1.0f;
  VkDeviceQueueCreateInfo queue{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
  queue.queueFamilyIndex = context.queue_family;
  queue.queueCount = 1;
  queue.pQueuePriorities = &priority;
  VkDeviceCreateInfo create_device{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
  create_device.queueCreateInfoCount = 1;
  create_device.pQueueCreateInfos = &queue;
  create_device.enabledExtensionCount = enabled_device_extensions.size();
  create_device.ppEnabledExtensionNames = enabled_device_extensions.data();
  vk_check(vkCreateDevice(context.physical, &create_device, nullptr, &context.device),
           "vkCreateDevice");
  vkGetDeviceQueue(context.device, context.queue_family, 0, &context.queue);
  vkGetPhysicalDeviceMemoryProperties(context.physical, &context.memory);

  VkCommandPoolCreateInfo pool{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
  pool.queueFamilyIndex = context.queue_family;
  pool.flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;
  vk_check(vkCreateCommandPool(context.device, &pool, nullptr, &context.pool),
           "vkCreateCommandPool");
  VkCommandBufferAllocateInfo allocate{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
  allocate.commandPool = context.pool;
  allocate.level = VK_COMMAND_BUFFER_LEVEL_PRIMARY;
  allocate.commandBufferCount = 1;
  vk_check(vkAllocateCommandBuffers(context.device, &allocate, &context.command),
           "vkAllocateCommandBuffers");
  VkFenceCreateInfo fence{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
  vk_check(vkCreateFence(context.device, &fence, nullptr, &context.fence), "vkCreateFence");

  ngx_check(NVSDK_NGX_VULKAN_Init_with_ProjectID(
                kProjectId, NVSDK_NGX_ENGINE_TYPE_CUSTOM, "1.0", data_path.c_str(),
                context.instance, context.physical, context.device, vkGetInstanceProcAddr,
                vkGetDeviceProcAddr, &common, NVSDK_NGX_Version_API),
            "NVSDK_NGX_VULKAN_Init_with_ProjectID");
  context.ngx_initialized = true;
  ngx_check(NVSDK_NGX_VULKAN_GetCapabilityParameters(&context.parameters),
            "NVSDK_NGX_VULKAN_GetCapabilityParameters");
  return context;
}

void print_capabilities(Context& context, uint32_t output_width, uint32_t output_height) {
  std::wstring data_path = wide_path(fs::current_path());
  std::wstring library_path = wide_path(fs::current_path() / "rel");
  auto common = common_info(library_path.c_str());
  auto discover = discovery(data_path.c_str(), &common);
  NVSDK_NGX_FeatureRequirement requirement{};
  NVSDK_NGX_Result requirement_result = NVSDK_NGX_VULKAN_GetFeatureRequirements(
      context.instance, context.physical, &discover, &requirement);
  std::cout << "feature_requirements_result=" << ngx_result(requirement_result)
            << " support_bits=0x" << std::hex
            << static_cast<uint32_t>(requirement.FeatureSupported) << std::dec
            << " min_hw=0x" << std::hex << requirement.MinHWArchitecture << std::dec
            << " min_os=" << requirement.MinOSVersion << '\n';
  int available = 0;
  int needs_driver = 0;
  unsigned major = 0, minor = 0;
  NVSDK_NGX_Parameter_GetI(context.parameters, NVSDK_NGX_Parameter_SuperSampling_Available,
                           &available);
  NVSDK_NGX_Parameter_GetI(context.parameters,
                           NVSDK_NGX_Parameter_SuperSampling_NeedsUpdatedDriver,
                           &needs_driver);
  NVSDK_NGX_Parameter_GetUI(context.parameters,
                            NVSDK_NGX_Parameter_SuperSampling_MinDriverVersionMajor, &major);
  NVSDK_NGX_Parameter_GetUI(context.parameters,
                            NVSDK_NGX_Parameter_SuperSampling_MinDriverVersionMinor, &minor);
  std::cout << "dlss_available=" << available << " needs_updated_driver=" << needs_driver
            << " min_driver=" << major << '.' << minor << '\n';
  for (auto quality : {NVSDK_NGX_PerfQuality_Value_MaxQuality,
                       NVSDK_NGX_PerfQuality_Value_DLAA}) {
    unsigned optimal_w = 0, optimal_h = 0, max_w = 0, max_h = 0, min_w = 0, min_h = 0;
    float sharpness = 0;
    NVSDK_NGX_Result result = NGX_DLSS_GET_OPTIMAL_SETTINGS(
        context.parameters, output_width, output_height, quality, &optimal_w, &optimal_h,
        &max_w, &max_h, &min_w, &min_h, &sharpness);
    std::cout << "optimal mode="
              << (quality == NVSDK_NGX_PerfQuality_Value_DLAA ? "dlaa" : "quality")
              << " result=" << ngx_result(result) << " render=" << optimal_w << 'x'
              << optimal_h << " range=" << min_w << 'x' << min_h << ".." << max_w << 'x'
              << max_h << " sharpness=" << sharpness << '\n';
  }
}

void create_feature(Context& context, uint32_t input_width, uint32_t input_height,
                    uint32_t output_width, uint32_t output_height) {
  NVSDK_NGX_DLSS_Create_Params create{};
  create.Feature.InWidth = input_width;
  create.Feature.InHeight = input_height;
  create.Feature.InTargetWidth = output_width;
  create.Feature.InTargetHeight = output_height;
  create.Feature.InPerfQualityValue =
      input_width == output_width && input_height == output_height
          ? NVSDK_NGX_PerfQuality_Value_DLAA
          : NVSDK_NGX_PerfQuality_Value_MaxQuality;
  create.InFeatureCreateFlags = static_cast<NVSDK_NGX_DLSS_Feature_Flags>(
      NVSDK_NGX_DLSS_Feature_Flags_MVLowRes | NVSDK_NGX_DLSS_Feature_Flags_AutoExposure);
  context.begin();
  NVSDK_NGX_Result result = NGX_VULKAN_CREATE_DLSS_EXT1(
      context.device, context.command, 1, 1, &context.feature, context.parameters, &create);
  ngx_check(result, "NGX_VULKAN_CREATE_DLSS_EXT1");
  context.submit();
  std::cout << "feature_create_result=" << ngx_result(result) << " mode="
            << (create.Feature.InPerfQualityValue == NVSDK_NGX_PerfQuality_Value_DLAA
                    ? "dlaa"
                    : "quality")
            << '\n';
}

void run_frames(Context& context, uint32_t input_width, uint32_t input_height,
                uint32_t output_width, uint32_t output_height, const fs::path& directory) {
  auto frames = read_manifest(directory);
  uint64_t color_bytes = checked_size(input_width, input_height, 8);
  uint64_t depth_bytes = checked_size(input_width, input_height, 4);
  uint64_t motion_bytes = checked_size(input_width, input_height, 4);
  uint64_t output_bytes = checked_size(output_width, output_height, 8);
  Image color = context.make_image(input_width, input_height, VK_FORMAT_R16G16B16A16_SFLOAT);
  Image depth = context.make_image(input_width, input_height, VK_FORMAT_R32_SFLOAT);
  Image motion = context.make_image(input_width, input_height, VK_FORMAT_R16G16_SFLOAT);
  Image output = context.make_image(output_width, output_height, VK_FORMAT_R16G16B16A16_SFLOAT);
  create_feature(context, input_width, input_height, output_width, output_height);
  auto color_resource = color.resource(false);
  auto depth_resource = depth.resource(false);
  auto motion_resource = motion.resource(false);
  auto output_resource = output.resource(true);

  for (size_t index = 0; index < frames.size(); ++index) {
    const auto& frame = frames[index];
    context.upload(color, read_exact(directory / (frame.stem + ".rgba"), color_bytes));
    context.upload(depth, read_exact(directory / (frame.stem + ".depth"), depth_bytes));
    context.upload(motion, read_exact(directory / (frame.stem + ".mv"), motion_bytes));
    if (output.layout == VK_IMAGE_LAYOUT_UNDEFINED) {
      context.begin();
      context.barrier(output, VK_IMAGE_LAYOUT_GENERAL, 0, VK_ACCESS_SHADER_WRITE_BIT,
                      VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,
                      VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT);
      context.submit();
    }
    NVSDK_NGX_VK_DLSS_Eval_Params evaluate{};
    evaluate.Feature.pInColor = &color_resource;
    evaluate.Feature.pInOutput = &output_resource;
    evaluate.pInDepth = &depth_resource;
    evaluate.pInMotionVectors = &motion_resource;
    evaluate.InJitterOffsetX = frame.jitter_x;
    evaluate.InJitterOffsetY = frame.jitter_y;
    evaluate.InReset = frame.reset || index == 0;
    evaluate.InMVScaleX = 1.0f;
    evaluate.InMVScaleY = 1.0f;
    evaluate.InRenderSubrectDimensions = {input_width, input_height};
    evaluate.InPreExposure = 1.0f;
    evaluate.InExposureScale = 1.0f;
    evaluate.InFrameTimeDeltaInMsec = 1000.0f / 24.0f;
    context.begin();
    auto started = std::chrono::steady_clock::now();
    NVSDK_NGX_Result result = NGX_VULKAN_EVALUATE_DLSS_EXT(
        context.command, context.feature, context.parameters, &evaluate);
    ngx_check(result, "NGX_VULKAN_EVALUATE_DLSS_EXT");
    context.submit();
    auto ended = std::chrono::steady_clock::now();
    auto bytes = context.download(output, output_bytes);
    write_exact(directory / (frame.stem + ".out"), bytes.data(), bytes.size());
    double milliseconds =
        std::chrono::duration<double, std::milli>(ended - started).count();
    std::cout << "frame=" << index << " stem=" << frame.stem
              << " reset=" << evaluate.InReset << " jitter=" << frame.jitter_x << ','
              << frame.jitter_y << " ngx=" << ngx_result(result) << " gpu_wait_ms="
              << std::fixed << std::setprecision(3) << milliseconds << '\n';
  }
}

void usage() {
  std::cerr << "usage:\n"
            << "  ngx probe GPU_INDEX OUT_W OUT_H\n"
            << "  ngx run GPU_INDEX IN_W IN_H OUT_W OUT_H DIRECTORY\n";
}

}  // namespace

int main(int argc, char** argv) {
  try {
    if (argc != 5 && argc != 8) {
      usage();
      return 2;
    }
    std::string operation = argv[1];
    uint32_t gpu_index = parse_u32(argv[2], "GPU index");
    if (operation == "probe" && argc == 5) {
      uint32_t output_width = parse_u32(argv[3], "output width");
      uint32_t output_height = parse_u32(argv[4], "output height");
      validate_dimensions(output_width, output_height, "output");
      auto context = initialize(gpu_index, fs::current_path() / "ngx-log");
      print_capabilities(context, output_width, output_height);
      return 0;
    }
    if (operation == "run" && argc == 8) {
      uint32_t input_width = parse_u32(argv[3], "input width");
      uint32_t input_height = parse_u32(argv[4], "input height");
      uint32_t output_width = parse_u32(argv[5], "output width");
      uint32_t output_height = parse_u32(argv[6], "output height");
      validate_dimensions(input_width, input_height, "input");
      validate_dimensions(output_width, output_height, "output");
      if (input_width > output_width || input_height > output_height)
        fail("input must not exceed output dimensions");
      fs::path directory = fs::absolute(argv[7]);
      if (!fs::is_directory(directory)) fail("DIRECTORY does not exist");
      auto context = initialize(gpu_index, directory / "ngx-log");
      print_capabilities(context, output_width, output_height);
      run_frames(context, input_width, input_height, output_width, output_height, directory);
      return 0;
    }
    usage();
    return 2;
  } catch (const std::exception& error) {
    std::cerr << "error: " << error.what() << '\n';
    return 1;
  }
}
