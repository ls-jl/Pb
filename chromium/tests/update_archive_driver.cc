#include "pen_update_archive.h"
#include <iostream>
int main(int argc, char** argv) {
  if (argc < 2) return 2;
  std::atomic_bool cancel(argc > 2 && std::string(argv[2]) == "cancel");
  pen::update::ArchiveLimits limits;
  if (argc > 2 && std::string(argv[2]) == "limit") limits.entry_bytes = 32;
  const auto version = pen::update::Version::Parse(argc > 3 ? argv[3] : "1.2.3");
  if (!version) return 2;
  auto result = pen::update::VerifyUpdateArchive(base::FilePath(argv[1]),
      *version, &cancel, limits);
  std::cout << static_cast<int>(result.error) << ' ' << result.archive_sha256 << ' '
            << result.archive_size << ' ' << result.app_id << ' '
            << result.target_version.ToString() << ' ' << result.files.size() << '\n';
  return result.ok() ? 0 : 1;
}
