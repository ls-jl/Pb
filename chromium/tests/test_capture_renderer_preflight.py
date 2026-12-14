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
"""Execute Renderer consent patch postimages, without an upstream checkout.

The complete added consent branch, completion/disconnect/cancel methods and the
DeleteAllUserMediaRequests cleanup prefix come from 0270. Subsequent series hunks
(including 0630) are applied with exact context in memory. The remaining Blink,
Mojo, GC, capability-enumeration and upstream lifecycle boundaries are mocked.
"""
import re
import unittest

from test_capture_permission_subscriptions import EMBEDDER, ROOT, run_fixture
from test_mpp_video_encoder_rates import method

TARGET = 'third_party/blink/renderer/modules/mediastream/user_media_client.cc'
PATCHES = ROOT / 'chromium/patches'
INITIAL = '0270-pen-capture-consent-preflight.patch'
CONCURRENT = '0630-capture-concurrent-native-consent.patch'


def hunks(path):
    """Read unified-diff hunks as exact pre/postimages, checking line counts."""
    target = None
    current = None
    result = []
    for line in path.read_text().splitlines(keepends=True):
        if line.startswith('diff --git '):
            target = line.split(' b/', 1)[1].strip()
            current = None
        elif line.startswith('@@ '):
            match = re.match(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(.*)', line)
            assert match, line
            current = dict(target=target, old=[], new=[], label=match[5].strip(),
                           old_count=int(match[2] or 1), new_count=int(match[4] or 1))
            result.append(current)
        elif current is not None and line[:1] in (' ', '+', '-'):
            if line[0] != '+':
                current['old'].append(line[1:])
            if line[0] != '-':
                current['new'].append(line[1:])
    for hunk in result:
        if hunk['target'] == TARGET:
            assert len(hunk['old']) == hunk['old_count'], (path.name, hunk['label'])
            assert len(hunk['new']) == hunk['new_count'], (path.name, hunk['label'])
        hunk['old'] = ''.join(hunk['old'])
        hunk['new'] = ''.join(hunk['new'])
    return result


def renderer_methods(concurrent=True):
    series = (PATCHES / 'series').read_text().splitlines()
    assert INITIAL in series and CONCURRENT in series
    assert series.index(INITIAL) < series.index(CONCURRENT)
    initial = [h for h in hunks(PATCHES / INITIAL) if h['target'] == TARGET]
    request = next(h for h in initial if h['label'].startswith('void UserMediaClient::RequestUserMedia('))
    # The upstream prologue only collects activation. Execute the actual added
    # branch and its full completion/disconnect methods, not a rewritten model.
    start = request['new'].index('  if (base::CommandLine::ForCurrentProcess()->HasSwitch("pen-capture-consent"))')
    end = request['new'].index('void UserMediaClient::EnqueueUserMediaRequest(')
    code = request['label'] + '\n' + request['new'][start:end]
    cancel = next(h for h in initial if 'void UserMediaClient::CancelUserMediaRequest(' in h['new'])
    code += method(cancel['new'], 'void UserMediaClient::CancelUserMediaRequest(') + '\n'
    cleanup = cancel['new'][cancel['new'].index('void UserMediaClient::DeleteAllUserMediaRequests()'):]
    # 0270's context ends after the device-queue cleanup. No claim is made about
    # the absent upstream tail or ContextDestroyed implementation.
    code += cleanup + '}\n'
    for name in series[series.index(INITIAL) + 1:]:
        if not name.strip() or name.startswith('#') or (name == CONCURRENT and not concurrent):
            continue
        for hunk in hunks(PATCHES / name):
            if hunk['target'] != TARGET:
                continue
            assert code.count(hunk['old']) == 1, (name, 'consent fragment context changed')
            code = code.replace(hunk['old'], hunk['new'], 1)
    return code


MOCKS = r'''
#include <iostream>
#include <set>
#define DCHECK_CALLED_ON_VALID_THREAD(value) ((void)0)
namespace base {
struct CommandLine {
  bool consent=true;
  static CommandLine* ForCurrentProcess() { static CommandLine instance;return &instance; }
  bool HasSwitch(const char* value) const {
    assert(std::string_view(value)=="pen-capture-consent");return consent;
  }
};
}
namespace renderer {
template<class T> using Vector=std::vector<T>;
template<class T> using Member=T*;
template<class T> struct HeapHashSet : std::set<T> {
  bool Contains(T value) const { return this->contains(value); }
};
using base::BindOnce;
template<class T> auto WrapWeakPersistent(T* value) { return value->weak_factory_.GetWeakPtr(); }
namespace mojom::blink {
enum class PermissionName { AUDIO_CAPTURE,VIDEO_CAPTURE };
using PermissionDescriptorPtr=std::shared_ptr<PermissionName>;
enum class PermissionStatus { GRANTED,DENIED,ASK };
struct PermissionStatusWithDetails { PermissionStatus status; };
using PermissionStatusWithDetailsPtr=std::shared_ptr<PermissionStatusWithDetails>;
enum class MediaStreamType { DEVICE_AUDIO_CAPTURE,DEVICE_VIDEO_CAPTURE,DISPLAY_VIDEO_CAPTURE };
enum class MediaStreamRequestResult { PERMISSION_DENIED };
}
using Permission=mojom::blink::PermissionName;
using PermissionStatus=mojom::blink::PermissionStatus;
using StreamType=mojom::blink::MediaStreamType;
using Statuses=Vector<mojom::blink::PermissionStatusWithDetailsPtr>;
static auto CreatePermissionDescriptor(Permission name) { return std::make_shared<Permission>(name); }
static auto CreateVideoCapturePermissionDescriptor(bool ptz) {
  assert(!ptz);return CreatePermissionDescriptor(Permission::VIDEO_CAPTURE);
}
enum class UserMediaRequestType { kUserMedia,kDisplayMedia };
struct UserMediaRequest {
  bool audio,video;
  StreamType audio_type=StreamType::DEVICE_AUDIO_CAPTURE,video_type=StreamType::DEVICE_VIDEO_CAPTURE;
  UserMediaRequestType type=UserMediaRequestType::kUserMedia;
  unsigned failures=0;
  std::function<void()> on_fail;
  base::WeakPtrFactory<UserMediaRequest> weak_factory_{this};
  UserMediaRequest(bool audio,bool video):audio(audio),video(video) {}
  bool Audio() const { return audio; }
  bool Video() const { return video; }
  auto AudioMediaStreamType() const { return audio_type; }
  auto VideoMediaStreamType() const { return video_type; }
  auto MediaRequestType() const { return type; }
  void Fail(mojom::blink::MediaStreamRequestResult result,const char*) {
    assert(result==mojom::blink::MediaStreamRequestResult::PERMISSION_DENIED);
    assert(++failures==1);auto callback=on_fail;if(callback)callback();
  }
};
enum class TaskType { kPermission };
struct Context {
  bool destroyed=false;
  bool IsContextDestroyed() const { return destroyed; }
  int GetTaskRunner(TaskType) const { return 0; }
};
struct LocalFrame {
  using IsCapturingMediaCallback=std::function<bool()>;
  unsigned callback_resets=0;
  void SetIsCapturingMediaCallback(IsCapturingMediaCallback) { ++callback_resets; }
};
struct Queue {
  unsigned cancelled=0,cleared=0;
  void CancelUserMediaRequest(UserMediaRequest*) { ++cancelled; }
  void DeleteAllUserMediaRequests() { ++cleared; }
};
struct PermissionRemote {
  struct Pending {
    Vector<mojom::blink::PermissionDescriptorPtr> permissions;
    base::OnceCallback<void(Statuses)> callback;
  };
  bool bound=false;
  unsigned binds=0;
  Vector<Pending> pending;
  base::OnceClosure disconnect;
  bool is_bound() const { return bound; }
  int BindNewPipeAndPassReceiver(int) { assert(!bound);bound=true;++binds;return 0; }
  void set_disconnect_handler(base::OnceClosure callback) { disconnect=std::move(callback); }
  void reset() { bound=false; }
  PermissionRemote* operator->() { assert(bound);return this; }
  void RequestPermissions(Vector<mojom::blink::PermissionDescriptorPtr> permissions,
                          base::OnceCallback<void(Statuses)> callback) {
    pending.push_back({std::move(permissions),std::move(callback)});
  }
  void Reply(size_t index,Statuses statuses) {
    auto callback=std::move(pending.at(index).callback);callback.Run(std::move(statuses));
  }
  void Disconnect() { assert(bound);auto callback=std::move(disconnect);callback.Run(); }
};
static void ConnectToPermissionService(Context* context,int) { assert(context&&!context->destroyed); }
struct UserMediaClient {
  Context context;
  LocalFrame local_frame;
  LocalFrame* frame_=&local_frame;
  PermissionRemote pen_permission_service_;
  HeapHashSet<Member<UserMediaRequest>> pen_permission_requests_;
  Queue devices,display;
  Queue* pending_device_requests_=&devices;
  Queue* pending_display_requests_=&display;
  Vector<UserMediaRequest*> enumerated;
  base::WeakPtrFactory<UserMediaClient> weak_factory_{this};
  Context* GetExecutionContext() { return &context; }
  void RequestUserMedia(UserMediaRequest*);
  void PenConsentComplete(UserMediaRequest*,Statuses);
  void PenConsentDisconnected();
  void CancelUserMediaRequest(UserMediaRequest*);
  void DeleteAllUserMediaRequests();
  void EnqueueUserMediaRequest(UserMediaRequest* request) {
    assert(!request->failures);enumerated.push_back(request);
  }
};
PRODUCTION_RENDERER
static Statuses Granted(size_t count=1) {
  Statuses result;
  while (count--) result.push_back(std::make_shared<mojom::blink::PermissionStatusWithDetails>(
      mojom::blink::PermissionStatusWithDetails{PermissionStatus::GRANTED}));
  return result;
}
static void Concurrent() {
  UserMediaClient client;UserMediaRequest mic(true,false),camera(false,true);
  client.RequestUserMedia(&mic);client.RequestUserMedia(&camera);
  assert(!mic.failures&&!camera.failures);
  assert(client.pen_permission_requests_.size()==2&&client.enumerated.empty());
  assert(client.pen_permission_service_.binds==1);
  auto& remote=client.pen_permission_service_;
  assert(remote.pending.size()==2&&remote.pending[0].permissions.size()==1);
  assert(*remote.pending[0].permissions[0]==Permission::AUDIO_CAPTURE);
  assert(*remote.pending[1].permissions[0]==Permission::VIDEO_CAPTURE);
  remote.Reply(1,Granted());assert(client.enumerated.size()==1&&client.enumerated[0]==&camera);
  remote.Reply(0,Granted());assert(client.enumerated.size()==2&&client.enumerated[1]==&mic);
  client.PenConsentComplete(&mic,Granted());assert(client.enumerated.size()==2);
  assert(client.pen_permission_requests_.empty());
}
static void Bound() {
  UserMediaClient client;Vector<std::unique_ptr<UserMediaRequest>> requests;
  for (unsigned i=0;i<33;++i) {
    requests.push_back(std::make_unique<UserMediaRequest>(i%2==0,i%2!=0));
    client.RequestUserMedia(requests.back().get());
    assert(requests.back()->failures==(i==32?1u:0u));
  }
  assert(client.pen_permission_requests_.size()==32&&client.pen_permission_service_.pending.size()==32);
  assert(client.enumerated.empty());client.pen_permission_service_.Reply(0,Granted());
  UserMediaRequest replacement(true,true);client.RequestUserMedia(&replacement);
  assert(!replacement.failures&&client.pen_permission_requests_.size()==32);
  assert(client.pen_permission_service_.pending.back().permissions.size()==2);
  client.pen_permission_service_.Disconnect();
  assert(client.pen_permission_requests_.empty()&&replacement.failures==1);
  for (unsigned i=1;i<32;++i) assert(requests[i]->failures==1);
  assert(!requests[0]->failures);
}
static void ResponsesAndCancel() {
  for (unsigned variant=0;variant<5;++variant) {
    UserMediaClient client;UserMediaRequest request(true,true);client.RequestUserMedia(&request);
    auto statuses=Granted(2);
    if (variant==0) statuses.pop_back();
    if (variant==1) statuses[0].reset();
    if (variant==2) statuses[0]->status=PermissionStatus::DENIED;
    if (variant==3) statuses[1]->status=PermissionStatus::ASK;
    if (variant==4) statuses.push_back(Granted()[0]);
    client.pen_permission_service_.Reply(0,std::move(statuses));
    assert(request.failures==1&&client.enumerated.empty()&&client.pen_permission_requests_.empty());
  }
  {
    UserMediaClient client;UserMediaRequest request(true,true);client.RequestUserMedia(&request);
    client.pen_permission_service_.Reply(0,Granted(2));
    assert(!request.failures&&client.enumerated.size()==1&&client.pen_permission_requests_.empty());
  }
  UserMediaClient client;UserMediaRequest request(true,false);
  client.RequestUserMedia(&request);client.CancelUserMediaRequest(&request);
  assert(client.devices.cancelled==1&&client.display.cancelled==1&&client.pen_permission_requests_.empty());
  client.pen_permission_service_.Reply(0,Granted());
  assert(!request.failures&&client.enumerated.empty());
  auto removed=std::make_unique<UserMediaRequest>(false,true);
  client.RequestUserMedia(removed.get());client.CancelUserMediaRequest(removed.get());removed.reset();
  client.pen_permission_service_.Reply(1,Granted());assert(client.enumerated.empty());
}
static void DisconnectAndReentry() {
  UserMediaClient client;UserMediaRequest mic(true,false),camera(false,true),retry(true,false);
  client.RequestUserMedia(&mic);client.RequestUserMedia(&camera);
  mic.on_fail=[&]{client.RequestUserMedia(&retry);};
  client.pen_permission_service_.Disconnect();
  assert(mic.failures==1&&camera.failures==1&&!retry.failures);
  assert(client.pen_permission_requests_.size()==1&&client.pen_permission_service_.binds==2);
  client.pen_permission_service_.Reply(0,Granted());client.pen_permission_service_.Reply(1,Granted());
  assert(client.enumerated.empty());client.pen_permission_service_.Reply(2,Granted());
  assert(client.enumerated.size()==1&&client.enumerated[0]==&retry);
}
static void Teardown() {
  {
    UserMediaClient client;UserMediaRequest request(true,false);client.RequestUserMedia(&request);
    client.DeleteAllUserMediaRequests();
    assert(!client.pen_permission_service_.is_bound()&&client.pen_permission_requests_.empty());
    assert(client.local_frame.callback_resets==1&&client.devices.cleared==1);
    client.pen_permission_service_.Reply(0,Granted());assert(client.enumerated.empty()&&!request.failures);
  }
  for (bool disconnect:{false,true}) {
    UserMediaClient client;UserMediaRequest request(true,false);client.RequestUserMedia(&request);
    client.context.destroyed=true;
    if (disconnect) client.pen_permission_service_.Disconnect();
    else client.pen_permission_service_.Reply(0,Granted());
    assert(client.enumerated.empty()&&!request.failures&&client.pen_permission_requests_.empty());
  }
  {
    UserMediaClient client;UserMediaRequest request(true,false);client.RequestUserMedia(&request);
    client.frame_=nullptr;client.pen_permission_service_.Reply(0,Granted());
    assert(client.enumerated.empty()&&!request.failures&&client.pen_permission_requests_.empty());
  }
  {
    auto client=std::make_unique<UserMediaClient>();UserMediaRequest request(true,false);
    client->RequestUserMedia(&request);auto reply=std::move(client->pen_permission_service_.pending[0].callback);
    auto disconnect=std::move(client->pen_permission_service_.disconnect);client.reset();
    reply.Run(Granted());disconnect.Run();assert(!request.failures);
  }
}
static void PhysicalOnly() {
  for (unsigned variant=0;variant<3;++variant) {
    UserMediaClient client;UserMediaRequest request(true,true);
    if (variant==0) request.type=UserMediaRequestType::kDisplayMedia;
    if (variant==1) request.audio_type=StreamType::DISPLAY_VIDEO_CAPTURE;
    if (variant==2) request.video_type=StreamType::DISPLAY_VIDEO_CAPTURE;
    client.RequestUserMedia(&request);
    assert(request.failures==1&&client.enumerated.empty()&&client.pen_permission_service_.pending.empty());
  }
}
}
int main(int argc,char** argv) {
  using namespace renderer;
  base::Drain();
  Concurrent();std::cout<<"renderer_concurrent PASS\n";
  if (argc>1) {assert(std::string_view(argv[1])=="concurrent");return 0;}
  Bound();std::cout<<"renderer_bound PASS\n";
  ResponsesAndCancel();std::cout<<"renderer_responses_cancel PASS\n";
  DisconnectAndReentry();std::cout<<"renderer_disconnect_reentry PASS\n";
  Teardown();std::cout<<"renderer_teardown PASS\n";
  PhysicalOnly();std::cout<<"renderer_physical_only PASS\n";
  assert(base::tasks.empty());
}
'''


class RendererPreflight(unittest.TestCase):
    def test_latest_series_concurrent_preflight_and_lifecycle(self):
        code = MOCKS.replace('PRODUCTION_RENDERER', renderer_methods())
        result = run_fixture((EMBEDDER / 'pen_capture_permissions.cc').read_text(), requests=code)
        self.assertEqual(len(result.stdout.splitlines()), 6, result.stdout)

    def test_0270_single_inflight_gate_fails_concurrency_regression(self):
        code = MOCKS.replace('PRODUCTION_RENDERER', renderer_methods(concurrent=False))
        result = run_fixture((EMBEDDER / 'pen_capture_permissions.cc').read_text(),
                             requests=code, case='concurrent', expect_failure=True)
        self.assertIn('!mic.failures&&!camera.failures', result.stderr)


if __name__ == '__main__':
    unittest.main()
