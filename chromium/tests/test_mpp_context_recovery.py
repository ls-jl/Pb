# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute the actual production patch's mapping/policy blocks under sanitizers."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
PATCH=ROOT/'chromium/patches/0490-recover-pen-mpp-context-disconnect.patch'

def additions(path):
    selected=False;lines=[]
    for line in PATCH.read_text().splitlines():
        if line.startswith('diff --git '):selected=line==f'diff --git a/{path} b/{path}'
        elif selected and line.startswith('+') and not line.startswith('+++'):lines.append(line[1:])
    assert lines,path
    return '\n'.join(lines)

class MppContextRecoveryTests(unittest.TestCase):
    def test_actual_decoder_classification_and_bounded_seekable_recovery(self):
        renderer=additions('media/renderers/video_renderer_impl.cc')
        changed=re.search(r'void VideoRendererImpl::OnDecoderChanged\(VideoDecoder\* decoder\) \{.*?\n\}',renderer,re.S).group()
        mapping=re.search(r'status = \{pen_mpp_decoder_.*?;',renderer,re.S).group()
        self.assertIn('case DecoderStatus::Codes::kDisconnected:',PATCH.read_text())
        linux=additions('third_party/blink/renderer/platform/media/web_media_player_impl.cc')
        self.assertIn('#if BUILDFLAG(IS_LINUX)',linux)
        policy='\n'.join(line for line in linux.splitlines() if not line.startswith('#'))
        source=r'''
#include <cassert>
#include <cstdint>
#include <sstream>
#include <utility>
#define DCHECK(x) assert(x)
#define LOG(x) test_log
std::ostringstream test_log;
namespace media {constexpr int PIPELINE_ERROR_HARDWARE_CONTEXT_RESET=23;}
constexpr int PIPELINE_ERROR_HARDWARE_CONTEXT_RESET=23,PIPELINE_ERROR_DISCONNECTED=25;
namespace base {
struct TimeTicks {int64_t value=0;static int64_t clock;static TimeTicks Now(){return {clock};}bool is_null()const{return value==0;}};
int64_t TimeTicks::clock=100;
int64_t operator-(TimeTicks a,TimeTicks b){return a.value-b.value;}
int64_t Seconds(int n){return n;}
}
enum class VideoDecoderType {kPenMpp,kFFmpeg};
struct VideoDecoder {VideoDecoderType type;VideoDecoderType GetDecoderType(){return type;}};
struct Runner {bool RunsTasksInCurrentSequence(){return true;}};
struct Status {int code,cause;};struct Result {int error(){return 7;}};
class VideoRendererImpl {public: Runner runner;Runner* task_runner_=&runner;bool pen_mpp_decoder_=false;
void OnDecoderChanged(VideoDecoder* decoder);
int Map(){Status status{};Result result;MAPPING;return status.code;}
};
CHANGED
struct Pipeline {bool running=true,suspended=false;bool IsPipelineRunning(){return running;}bool IsPipelineSuspended(){return suspended;}};
class WebMediaPlayerImpl {public:Pipeline pipeline;Pipeline* pipeline_controller_=&pipeline;
bool streaming=false,suppress_destruction_errors_=false;int restarts=0,errors=0;
base::TimeTicks last_pen_mpp_context_reset_;bool IsStreaming(){return streaming;}void ScheduleRestart(){++restarts;}
void OnError(int status){if(suppress_destruction_errors_)return;POLICY;++errors;}
};
int main(){
 VideoDecoder pen{VideoDecoderType::kPenMpp},software{VideoDecoderType::kFFmpeg};VideoRendererImpl renderer;
 assert(renderer.Map()==PIPELINE_ERROR_DISCONNECTED);
 renderer.OnDecoderChanged(&pen);assert(renderer.Map()==PIPELINE_ERROR_HARDWARE_CONTEXT_RESET);
 renderer.OnDecoderChanged(&software);assert(renderer.Map()==PIPELINE_ERROR_DISCONNECTED);
 renderer.OnDecoderChanged(nullptr);assert(renderer.Map()==PIPELINE_ERROR_DISCONNECTED);
 WebMediaPlayerImpl player;player.OnError(23);assert(player.restarts==1&&player.errors==0);
 player.OnError(23);assert(player.restarts==1&&player.errors==1);
 base::TimeTicks::clock=129;player.OnError(23);assert(player.restarts==1);
 base::TimeTicks::clock=130;player.OnError(23);assert(player.restarts==2);
 base::TimeTicks::clock=120;player.OnError(23);assert(player.restarts==2);
 for(int kind=0;kind<5;++kind){WebMediaPlayerImpl refused;
   if(kind==0)refused.streaming=true;if(kind==1)refused.pipeline.running=false;
   if(kind==2)refused.pipeline.suspended=true;if(kind==3)refused.suppress_destruction_errors_=true;
   refused.OnError(kind==4?25:23);assert(refused.restarts==0);
 }
}
'''.replace('MAPPING',mapping).replace('CHANGED',changed).replace('POLICY',policy)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);cc=root/'test.cc';binary=root/'test';cc.write_text(source)
            subprocess.run(['c++','-std=c++20','-O1','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',str(cc),'-o',str(binary)],check=True,timeout=20)
            subprocess.run([str(binary)],check=True,timeout=5)

if __name__=='__main__':unittest.main()
