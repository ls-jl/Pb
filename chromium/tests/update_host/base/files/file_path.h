// Host-only FilePath adapter. Production syntax checks use Chromium's header.
#ifndef PEN_UPDATE_TEST_FILE_PATH_H_
#define PEN_UPDATE_TEST_FILE_PATH_H_
#include <string>
namespace base {
class FilePath {
 public:
  explicit FilePath(std::string path = {}) : path_(std::move(path)) {}
  std::string AsUTF8Unsafe() const { return path_; }
 private:
  std::string path_;
};
}
#endif
