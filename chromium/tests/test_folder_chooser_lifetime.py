"""Execute the production folder-scan reply; Views/document boundaries mocked."""
import os
from pathlib import Path
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

ROOT = Path(__file__).resolve().parents[2]
source = (ROOT / 'chromium/embedder/pen_file_chooser.cc').read_text()
actual = method(source, 'void FileChooserView::ReceivedFolder(')
fixture = r'''
#include "pen_upload_files.h"
#include <cassert>
#include <memory>
#include <utility>
struct Document {bool live = true; void* AsRenderFrameHostIfValid() { return live ? this : nullptr; }};
struct FileChooserView {
  bool listener_ = true, loading_ = true, failed_ = false, reviewing_folder_ = false;
  uint64_t epoch_ = 8; size_t page_ = 3;
  Document document_;
  pen::uploads::FolderError folder_error_ = pen::uploads::FolderError::kNone;
  std::shared_ptr<pen::uploads::Folder> folder_;
  unsigned rebuilds = 0, cancellations = 0;
  void Cancel() { listener_ = false; ++cancellations; }
  void Rebuild() { ++rebuilds; }
  void ReceivedFolder(uint64_t, pen::uploads::Folder);
};
namespace uploads = pen::uploads;
PRODUCTION
int main() {
  uploads::Folder folder; folder.ok = true; folder.error = uploads::FolderError::kNone;
  folder.directory.path = "chosen"; folder.files.resize(64);
  { FileChooserView view; view.ReceivedFolder(8, folder);
    assert(!view.loading_ && !view.failed_ && view.reviewing_folder_ && view.page_ == 0);
    assert(view.folder_->files.size() == 64 && view.folder_->directory.path == "chosen" && view.rebuilds == 1);
    view.epoch_ = 9; view.ReceivedFolder(8, {});
    assert(view.folder_->files.size() == 64 && view.rebuilds == 1);
  }
  { FileChooserView view; view.listener_ = false; view.ReceivedFolder(8, folder);
    assert(!view.folder_ && view.rebuilds == 0 && view.cancellations == 0); }
  { FileChooserView view; view.document_.live = false; view.ReceivedFolder(8, folder);
    assert(!view.folder_ && view.rebuilds == 0 && view.cancellations == 1); }
  { FileChooserView view; folder.ok = false; folder.error = uploads::FolderError::kLimit;
    view.ReceivedFolder(8, folder);
    assert(!view.loading_ && view.failed_ && !view.reviewing_folder_ && !view.folder_);
    assert(view.folder_error_ == uploads::FolderError::kLimit && view.rebuilds == 1); }
}
'''
with tempfile.TemporaryDirectory(prefix='pb-folder-reply-') as temporary:
    cpp = Path(temporary) / 'test.cc'
    binary = Path(temporary) / 'test'
    cpp.write_text(fixture.replace('PRODUCTION', actual))
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                    '-I'+str(ROOT / 'chromium/embedder'), str(cpp), '-o', str(binary)], check=True, timeout=60)
    subprocess.run([str(binary)], check=True, timeout=15, env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
print('Actual folder scan reply: review, >32 files, cancellation, document loss, stale epoch and failure passed')
