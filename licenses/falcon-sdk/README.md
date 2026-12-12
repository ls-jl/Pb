# Falcon / HaasUI JSAPI inputs

The checked-in SDK is a third-party input, not part of the Pb dual grant.
`jsapi/CMakeLists.txt` compiles the SDK's C++ implementations into the JSAPI
library. Headers and the externally provided firmware host are different
inputs; neither the host nor its rights are supplied by Pb.

The offline bundle preserves the copyright blocks for the included SDK
files (Alibaba, AOSP, Apple and others), including the exact Dropbox json11
and QuickJS notices in the adjacent directories. The presence of AOSP
Apache-2.0 declarations or a permissive upstream header does not license the
whole SDK. No blanket source or binary redistribution grant has been verified
for the remaining vendor code. This remains a public-distribution blocker.
No linking exception or redistribution permission is granted by this notice.
