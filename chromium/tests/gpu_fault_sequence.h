// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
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
