// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
#ifndef PEN_GPU_FAULT_SEQUENCE_H_
#define PEN_GPU_FAULT_SEQUENCE_H_
namespace pen::diagnostic {
struct FaultOperations {
  virtual ~FaultOperations()=default;
  virtual bool Admit()=0;
  virtual bool Draw(unsigned)=0;
  virtual bool ReadFault(int&,int&)=0;
  virtual bool InjectFault()=0;
  virtual bool WaitTick()=0;
};
struct FaultResult {
  bool initial=false,injected=false,retired=false;
  int arm=-1,status=-1;
  bool success() const {return initial && injected && retired && arm==2 && status==3;}
};
inline FaultResult RunFaultSequence(FaultOperations& io) {
  FaultResult result;
  if(!io.Admit() || !io.ReadFault(result.arm,result.status) || result.arm || result.status || !io.Draw(0))return result;
  result.initial=true;
  if(!io.Admit() || !io.InjectFault())return result;
  do {
    if(!io.Admit() || !io.ReadFault(result.arm,result.status) || result.arm!=2)return result;
    result.injected=true;
    if(result.status==3) {result.retired=true;return result;}
    if(result.status!=2)return result;
  } while(io.WaitTick());
  // An observation deadline is not retirement or permission to force cleanup.
  return result;
}
}  // namespace pen::diagnostic
#endif
