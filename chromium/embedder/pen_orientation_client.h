// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#ifndef PEN_BROWSER_ORIENTATION_CLIENT_H_
#define PEN_BROWSER_ORIENTATION_CLIENT_H_
#include "pen_browser/pen-orientation.h"
#include "base/functional/callback.h"
#include "base/memory/weak_ptr.h"
#include "base/task/sequenced_task_runner.h"
#include "base/timer/timer.h"
#include <optional>
#include <string>

namespace pen {
std::string CurrentBrowserMode();
int CurrentPageToolsInset();
std::optional<pen_orientation_state> CurrentOrientation();

class OrientationClient {
 public:
  OrientationClient(scoped_refptr<base::SequencedTaskRunner>,
      base::RepeatingCallback<bool(const pen_orientation_state&)>,
      base::RepeatingCallback<bool()> keyboard_open);
  ~OrientationClient();
  void Request(unsigned action,unsigned mode=0);
  const std::optional<pen_orientation_state>& state() const { return state_; }
 private:
  void Poll();
  void Read(std::optional<pen_orientation_state>);
  std::string directory_,session_;
  uint32_t generation_=0,sequence_=0;
  bool pending_=false;
  std::optional<pen_orientation_state> state_;
  scoped_refptr<base::SequencedTaskRunner> io_;
  base::RepeatingCallback<bool(const pen_orientation_state&)> changed_;
  base::RepeatingCallback<bool()> keyboard_open_;
  base::RepeatingTimer timer_;
  base::WeakPtrFactory<OrientationClient> weak_factory_{this};
};
}  // namespace pen
#endif
