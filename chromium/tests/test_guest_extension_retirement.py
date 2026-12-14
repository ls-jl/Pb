#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute actual RetireGuestDirectory with explicit Base/task-runner boundaries.

Uses real GuestDirectory, tmpfs, filesystem writes and an ordered worker thread.
Only Base RunLoop/closures/NoDestructor and the extension task-runner accessor
are modeled. This is not Chromium scheduler, DNR runtime, or hardware acceptance.
Never starts GN/Ninja or changes the production helper.
--characterize-deferred-index separately reproduces the asynchronous indexing
boundary hazard; it is not one of the six contract tests or a safety pass.
"""

import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'chromium/embedder/pen_extensions_system.cc'
CONTEXT = ROOT / 'chromium/embedder/pen_browser_context.cc'
INCLUDE = ROOT / 'chromium/embedder'


def extract_method(source, signature):
    start = source.index(signature)
    depth = 0
    tokens = re.finditer(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|[{}]',
                         source[start:], re.DOTALL)
    for token in tokens:
        value = token.group()
        if value.startswith('//') or value.startswith('/*') or value.startswith('"'):
            continue
        if value.startswith('{'):
            depth += 1
        elif value == '}':
            depth -= 1
            if depth == 0:
                return source[start:start + token.end()]
    raise ValueError('Unterminated production method: ' + signature)


HARNESS = r'''
#include "pen_guest_directory.h"
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <deque>
#include <fstream>
#include <functional>
#include <iostream>
#include <mutex>
#include <stdexcept>
#include <thread>

using Closure = std::function<void()>;
namespace fs = std::filesystem;
using namespace std::chrono_literals;

void Require(bool condition, const char* error) {
  if (!condition) throw std::runtime_error(error);
}

namespace boundary {
std::mutex ui_mutex;
std::condition_variable ui_ready;
std::deque<Closure> ui_tasks;
int loop_depth = 0;
int run_count = 0;
std::mutex trace_mutex;
std::vector<std::string> trace;
std::vector<std::string> owned_paths;
void Trace(const std::string& event) {
  std::lock_guard lock(trace_mutex);
  trace.push_back(event);
}
void PostReply(Closure reply) {
  { std::lock_guard lock(ui_mutex); ui_tasks.push_back(std::move(reply)); }
  ui_ready.notify_all();
}
}

// Explicit Base boundary. The default nested RunLoop does not run normal
// application reply tasks, matching base/run_loop.h's documented semantics.
namespace base {
class RunLoop {
 public:
  enum class Type { kDefault, kNestableTasksAllowed };
  explicit RunLoop(Type type = Type::kDefault) : type_(type) {}
  Closure QuitClosure() { return [this] { quit_ = true; }; }
  void Run() {
    ++boundary::run_count;
    ++boundary::loop_depth;
    struct Depth { ~Depth() { --boundary::loop_depth; } } depth;
    while (!quit_) {
      Closure task;
      {
        std::unique_lock lock(boundary::ui_mutex);
        Require(boundary::ui_ready.wait_for(lock, 2s, [] {
          return !boundary::ui_tasks.empty();
        }), "reply never dispatched (bounded scheduler watchdog)");
        Require(type_ == Type::kNestableTasksAllowed || boundary::loop_depth == 1,
                "default nested RunLoop blocks the ordinary quit reply");
        task = std::move(boundary::ui_tasks.front());
        boundary::ui_tasks.pop_front();
      }
      task();
    }
  }
 private:
  Type type_;
  bool quit_ = false;
};
inline Closure DoNothing() { return [] {}; }
template<class T> class NoDestructor {
 public:
  NoDestructor() : value_(new T()) {}
  T* operator->() { return value_; }
 private:
  // Kept reachable from the production static: intentional quarantine is not
  // an unrooted allocator leak. Test cleanup removes paths only after IO joins.
  T* value_;
};
}
#define FROM_HERE 0
#define LOG(level) std::cerr

// Explicit extension task-runner boundary, backed by a real FIFO worker.
class OrderedRunner {
 public:
  OrderedRunner() : thread_([this] { Worker(); }) {}
  ~OrderedRunner() { Join(); }
  void Post(Closure task) {
    { std::lock_guard lock(mutex_); tasks_.push_back(std::move(task)); }
    ready_.notify_all();
  }
  bool PostTaskAndReply(int, Closure task, Closure reply) {
    ++attempts;
    if (reject) return false;
    Post([task = std::move(task), reply = std::move(reply)]() mutable {
      task();
      boundary::Trace("barrier");
      boundary::PostReply([reply = std::move(reply)]() mutable {
        boundary::Trace("reply");
        reply();
      });
    });
    accepted = true;
    Require(fs::is_directory(path), "directory deleted while writer is paused");
    Require(started && !writer_done, "writer was not paused before barrier post");
    Release();
    return true;
  }
  void QueuePausedWrite(const std::string& root) {
    path = root;
    Post([this] {
      {
        std::unique_lock lock(gate_mutex_);
        started = true;
        gate_ready_.notify_all();
        Require(gate_ready_.wait_for(lock, 2s, [this] { return release_; }),
                "paused writer release watchdog");
      }
      saw_existing_directory = fs::is_directory(path);
      fs::create_directories(fs::path(path) / "DNR Extension Rules" / "fixture");
      std::ofstream output(fs::path(path) / "DNR Extension Rules" / "fixture" / "rules.json");
      output << "[{\"id\":1}]";
      output.close();
      Require(output.good(), "real worker write failed");
      if (defer_indexing) {
        // Explicit asynchronous decoder boundary: upstream's independent
        // refcounted IndexHelper can retain JSON + path after FileSequenceHelper
        // deletion. It is not part of the task queue until decoder completion.
        std::lock_guard lock(mutex_);
        deferred_indexing_ = [path = path] {
          const auto indexed = fs::path(path) / "DNR Extension Rules" / "fixture" / "rules.fbs";
          fs::create_directories(indexed.parent_path());
          std::ofstream output(indexed);
          output << "deferred-index";
          output.close();
          Require(output.good(), "deferred decoder persistence failed");
          boundary::Trace("deferred_index");
        };
      }
      boundary::Trace("write");
      writer_done = true;
    });
    // Models the already-queued FileSequenceBridge DeleteSoon boundary.
    Post([this] {
      Require(writer_done, "file helper deleted before its queued write");
      boundary::Trace("helper_deleted");
      helper_deleted = true;
    });
    std::unique_lock lock(gate_mutex_);
    Require(gate_ready_.wait_for(lock, 2s, [this] { return started.load(); }),
            "writer did not reach pause gate");
  }
  void Release() {
    { std::lock_guard lock(gate_mutex_); release_ = true; }
    gate_ready_.notify_all();
  }
  void CompleteDeferredIndexing() {
    Closure completion;
    { std::lock_guard lock(mutex_); completion = std::move(deferred_indexing_); }
    Require(static_cast<bool>(completion), "decoder completion was not retained");
    Post(std::move(completion));
  }
  void Join() {
    if (!thread_.joinable()) return;
    Release();
    { std::lock_guard lock(mutex_); stop_ = true; }
    ready_.notify_all();
    thread_.join();
  }
  bool reject = false;
  bool defer_indexing = false;
  bool accepted = false;
  int attempts = 0;
  std::string path;
  std::atomic<bool> started = false;
  std::atomic<bool> writer_done = false;
  std::atomic<bool> helper_deleted = false;
  std::atomic<bool> saw_existing_directory = false;
  std::string worker_error;
 private:
  void Worker() {
    while (true) {
      Closure task;
      {
        std::unique_lock lock(mutex_);
        ready_.wait(lock, [this] { return stop_ || !tasks_.empty(); });
        if (tasks_.empty()) return;
        task = std::move(tasks_.front());
        tasks_.pop_front();
      }
      try { task(); }
      catch (const std::exception& error) { worker_error = error.what(); }
    }
  }
  std::mutex mutex_, gate_mutex_;
  std::condition_variable ready_, gate_ready_;
  std::deque<Closure> tasks_;
  Closure deferred_indexing_;
  bool release_ = false, stop_ = false;
  std::thread thread_;
};
OrderedRunner* runner;
namespace extensions {
OrderedRunner* GetExtensionFileTaskRunner() { return runner; }
}

namespace pen {
PRODUCTION_RETIREMENT_METHOD
}

std::unique_ptr<pen::GuestDirectory> NewDirectory() {
  auto directory = pen::GuestDirectory::Create();
  Require(directory != nullptr, "actual GuestDirectory could not find tmpfs");
  boundary::owned_paths.push_back(directory->path());
  struct stat info;
  Require(stat(directory->path().c_str(), &info) == 0 && (info.st_mode & 0777) == 0700,
          "actual Guest directory is not private 0700");
  return directory;
}

int main(int argc, char** argv) {
  if (argc != 2) return 2;
  const std::string mode = argv[1];
  OrderedRunner target;
  runner = &target;
  int result = 0;
  try {
    if (mode == "null") {
      pen::RetireGuestDirectory(nullptr);
      Require(target.attempts == 0 && boundary::run_count == 0,
              "null retirement touched the scheduler");
    } else {
      auto directory = NewDirectory();
      const auto path = directory->path();
      target.defer_indexing = mode == "deferred-index";
      target.QueuePausedWrite(path);
      target.reject = mode == "reject";
      if (mode == "nested") {
        base::RunLoop outer(base::RunLoop::Type::kNestableTasksAllowed);
        boundary::PostReply([&] {
          pen::RetireGuestDirectory(std::move(directory));
          outer.QuitClosure()();
        });
        outer.Run();
      } else {
        pen::RetireGuestDirectory(std::move(directory));
      }
      if (mode == "reject") {
        Require(!target.accepted && target.attempts == 1 && boundary::run_count == 0,
                "rejected barrier entered a RunLoop");
        Require(fs::is_directory(path) && !target.writer_done,
                "quarantine deleted a directory with an outstanding writer");
        target.Join();
        Require(fs::is_regular_file(fs::path(path) / "DNR Extension Rules" / "fixture" / "rules.json"),
                "quarantined RAM tree did not remain writable for existing IO");
      } else if (mode == "deferred-index") {
        Require(!fs::exists(path), "ordered retirement did not remove tree before late callback");
        target.CompleteDeferredIndexing();
        target.Join();
        Require(!fs::exists(path), "deferred indexing callback recreated the retired Guest tree");
      } else {
        // Also releases the writer for the eager-delete negative control,
        // whose replacement helper never posts a barrier.
        target.Join();
        Require(target.saw_existing_directory, "late writer recreated an eagerly deleted Guest tree");
        Require(target.helper_deleted && !fs::exists(path),
                "Guest tree retained/recreated after retirement");
        Require(boundary::trace == std::vector<std::string>{"write", "helper_deleted", "barrier", "reply"},
                "write/helper-deletion/barrier/reply FIFO order violated");
      }
      Require(target.worker_error.empty(), target.worker_error.c_str());
    }
    std::cout << mode << ": actual helper / real tmpfs cleanup checks passed\n";
  } catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    result = 17;
  }
  target.Join();
  // Only test-owned paths, after every worker is joined. Quarantined production
  // owners deliberately outlive the process, so the fixture cleans their real
  // RAM artifacts explicitly without destroying those owners.
  for (const auto& path : boundary::owned_paths) {
    std::error_code error;
    fs::remove_all(path, error);
    if (error) result = 18;
  }
  return result;
}
'''


class GuestExtensionRetirementTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SOURCE.read_text()
        cls.body = extract_method(cls.source, 'void RetireGuestDirectory(')
        cls.scratch = tempfile.TemporaryDirectory(prefix='pen-guest-retirement-')
        cls.binary = Path(cls.scratch.name) / 'retirement'
        cls.compile(cls.body, cls.binary)
        print('Production retirement method SHA256:', hashlib.sha256(cls.body.encode()).hexdigest())
        print('Real GuestDirectory SHA256:', hashlib.sha256(
            (INCLUDE / 'pen_guest_directory.h').read_bytes()).hexdigest())

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    @classmethod
    def compile(cls, method, binary):
        unit = binary.with_suffix('.cc')
        unit.write_text(HARNESS.replace('PRODUCTION_RETIREMENT_METHOD', method))
        subprocess.run([os.environ.get('HOST_CXX', 'c++'), '-std=c++20', '-O1', '-g',
            '-Wall', '-Wextra', '-Werror', '-pthread', '-fsanitize=address,undefined',
            '-fno-pie', '-no-pie', '-I' + str(INCLUDE), str(unit), '-o', str(binary)],
            check=True, timeout=60)

    def invoke(self, mode, binary=None):
        return subprocess.run([str(binary or self.binary), mode], timeout=10,
            text=True, capture_output=True, env=dict(os.environ,
                ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',
                UBSAN_OPTIONS='halt_on_error=1:print_stacktrace=1'))

    def test_null_does_not_touch_task_runner(self):
        result = self.invoke('null')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_paused_fifo_write_and_helper_delete_precede_removal(self):
        result = self.invoke('ordered')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_nested_ui_retirement_can_dispatch_quit_reply(self):
        result = self.invoke('nested')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_rejected_post_quarantines_until_existing_worker_finishes(self):
        result = self.invoke('reject')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('cleanup deferred', result.stderr)

    def test_eager_delete_negative_control_recreates_guest_tree(self):
        binary = Path(self.scratch.name) / 'eager-control'
        self.compile('void RetireGuestDirectory(std::unique_ptr<GuestDirectory>) {}', binary)
        result = self.invoke('ordered', binary)
        self.assertEqual(result.returncode, 17, result.stdout + result.stderr)
        self.assertIn('late writer recreated', result.stderr)

    def test_production_call_follows_keyed_services_and_storage_partitions(self):
        source = CONTEXT.read_text()
        body = extract_method(source, 'BrowserContext::~BrowserContext(')
        self.assertLess(body.index('extension_context_services_->Shutdown()'),
                        body.index('ShutdownStoragePartitions()'))
        self.assertLess(body.index('ShutdownStoragePartitions()'),
                        body.index('RetireGuestDirectory(std::move(guest_directory_))'))


class GuestPackageFileSequenceBindingTest(unittest.TestCase):
    """Source binding only; does not replace the six executable FIFO tests.

Checks actual dispatch expressions, including the restore lambda, rather than
modeling another scheduler. An old unsequenced ThreadPool-call mutant must fail
the same assertion for each entry. Does not certify upstream decoder callbacks.
"""

    @classmethod
    def setUpClass(cls):
        cls.source = SOURCE.read_text()

    def assert_file_sequence(self, body):
        calls = []
        for match in re.finditer(r'\bPostTaskAndReplyWithResult\s*\(', body):
            depth = 1
            for token in re.finditer(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|[()]',
                                     body[match.end():], re.DOTALL):
                value = token.group()
                if value.startswith(('//', '/*', '"')):
                    continue
                depth += 1 if value == '(' else -1
                if depth == 0:
                    call = body[match.end():match.end() + token.end()]
                    if re.search(r'\bReadPackage\b', call):
                        self.assertTrue(body[:match.start()].rstrip().endswith(
                            'ext::GetExtensionFileTaskRunner()->'),
                            'ReadPackage must use the retirement file sequence, not ThreadPool')
                        calls.append(call)
                    break
            else:
                self.fail('Unterminated actual task dispatch')
        self.assertEqual(len(calls), 1, 'Expected exactly one bound ReadPackage dispatch per entry')
        retirement = extract_method(self.source, 'void RetireGuestDirectory(')
        self.assertIn('auto runner = ::extensions::GetExtensionFileTaskRunner();', retirement)
        self.assertIn('runner->PostTaskAndReply(', retirement)
        self.assertIn('namespace ext = ::extensions;', self.source)

    def check_entry(self, owner_signature, method_signature):
        owner = self.source[self.source.index(owner_signature):]
        body = extract_method(owner, method_signature)
        self.assert_file_sequence(body)
        old = body.replace('ext::GetExtensionFileTaskRunner()->', 'base::ThreadPool::')
        self.assertNotEqual(old, body, 'negative control did not change the actual dispatch')
        with self.assertRaisesRegex(AssertionError, 'retirement file sequence'):
            self.assert_file_sequence(old)

    def test_system_reload_package_indexing_uses_retirement_sequence(self):
        self.check_entry('class PenExtensionSystem final', 'void LoadExtensionForReload(')

    def test_native_runtime_package_indexing_uses_retirement_sequence(self):
        self.check_entry('class NativeRuntime final', 'void Execute(')

    def test_startup_restore_package_indexing_uses_retirement_sequence(self):
        self.check_entry('class ExtensionContextServices::Impl', 'void PrefsReady(')


if __name__ == '__main__':
    if sys.argv[1:] == ['--characterize-deferred-index']:
        # Separate opt-in hazard characterization: keep the original six
        # contract tests unchanged. Exit 0 here means reproduction succeeded,
        # never that the production retirement algorithm is safe.
        GuestExtensionRetirementTest.setUpClass()
        try:
            case = GuestExtensionRetirementTest()
            result = case.invoke('deferred-index')
            case.assertEqual(result.returncode, 17, result.stdout + result.stderr)
            case.assertIn('deferred indexing callback recreated', result.stderr)
            print('DEFERRED_INDEX_HAZARD_REPRODUCED: explicit decoder boundary; '
                  'production_cleanup_safe=false; actual_runtime_accepted=false')
        finally:
            GuestExtensionRetirementTest.tearDownClass()
    else:
        unittest.main()
