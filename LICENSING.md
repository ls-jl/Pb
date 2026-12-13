# Licensing Pb

[简体中文](LICENSING.zh-CN.md) | [Project notice and license](LICENSE) | [Copyright](COPYRIGHT)

**Only eligible original Pb code** is offered under
`AGPL-3.0-only OR LicenseRef-Pb-Alternative`. The choice applies to a
portion only to the extent its rightsholders can offer both routes. It is
not a license for everything in a checkout, an app package or a device.

| What you want to do | Where to start |
| --- | --- |
| Run Pb, modify it, sell copies or distribute a fork under the AGPL | Follow [AGPL version 3 only](LICENSES/AGPL-3.0-only.txt). No separate approval, CLA or license fee to Pb is required. |
| Obtain different terms for specific code and uses | Read the [policy](docs/licensing/alternative-license-policy.md) and [request instructions](docs/licensing/authorization-request.md). A request is not permission. |
| Check a dependency, patch, driver or asset | Read its notices and [third-party inventory](THIRD_PARTY_LICENSES.md). |
| Contribute, refer to Pb by name or use project infrastructure | See [Contributing](CONTRIBUTING.md), [CLA](CLA.md), [Trademarks](TRADEMARKS.md) and [Services](SERVICES.md), respectively. |

## Using the AGPL

The [root LICENSE](LICENSE) contains the full, unmodified [GNU AGPLv3](https://www.gnu.org/licenses/agpl-3.0.txt)
([OSI copy](https://opensource.org/license/agpl-3.0)). Pb selects
[version 3 only](https://spdx.org/licenses/AGPL-3.0-only.html). The example
at the end of the standard text does not opt Pb into later versions.
This guide adds no conditions.

- **Run or sell.** Running the unmodified program does not require publishing
  source. Commercial use is allowed. You can charge for copies or support;
  you cannot impose further restrictions on recipients' AGPL rights
  (sections 2, 4 and 10).
- **Share source.** Supply the license and preserve applicable copyright,
  license and no-warranty notices. When conveying a modified covered work,
  prominently state that you modified it and give a relevant date. License
  the covered work as a whole under the AGPL and check the interface rules in
  section 5(d). Independent works in a mere aggregate are distinct
  (sections 4 and 5).
- **Ship binaries.** Use a method in section 6 to provide the matching
  Corresponding Source, including required build, installation and control
  scripts. For a download under section 6(d), offer equivalent source access
  at no further charge, with clear directions next to the binary if hosted
  elsewhere. Check whether a User Product transfer also requires Installation
  Information. A branch tip or module-only archive is not a substitute for
  the source of the covered work you actually ship (sections 1 and 6).
- **Operate a modified version.** If it supports remote interaction over
  a computer network, prominently offer **all users interacting with it
  remotely** free network access to its Corresponding Source by a customary
  means of copying. This can apply without distributing copies. A local
  browser visiting a website does not by itself mean the site's users are
  interacting remotely with that browser (sections 0 and 13).

## Finding source and notices

Match the package version, notices and hashes to the distributor's download
page or included source instructions. Ask that distributor if a version is
missing. The [source delivery index](chromium/source-delivery/README.md)
identifies release-specific kernel materials, not clearance of the entire
product. Pb packages use a neutral filename for the complete root notice,
not an MIT label. The standalone AGPL copy omits the Pb preface.

Example for an AGPL build's legal notice screen, not a complete notice
bundle. Replace the placeholders and link to the actual materials:

> Pb [version] · Copyright [year and holders]\
> You may redistribute the covered software under GNU AGPL version 3 only.
> There is no warranty except as required by law or expressly provided.\
> [Full license] · [Corresponding Source for this version] · [Third-party notices]

## Requesting different terms

[LicenseRef-Pb-Alternative](LICENSES/LicenseRef-Pb-Alternative.txt) identifies
a separate written agreement, **not** a standing commercial license. Only
the relevant rightsholders can grant it. The [unsigned template](docs/licensing/alternative-license-template.md)
grants nothing. Only specified acts, code, licensee and term are covered;
the grant is nonexclusive, nontransferable and without sublicensing.

There is no automatic commercial, OEM, closed-source, affiliate, hosting,
brand or future-version permission under that route. Neither negotiations
nor expiry of a contract change the independent AGPL option. Questions:
[public project contact](https://github.com/ls-jl). Do not post private terms
or personal information there.

## Where the boundary falls

**Mixed works.** Preserve per-file notices and provenance. Chromium, copied
or patched upstream material, MIT, BSD, Apache, GPL, LGPL and OFL components,
fonts and vendor drivers retain their own terms. Kernel code and modules
keep their per-file GPL and other applicable terms. Neither Pb route waives
third-party source, notice or redistribution obligations.

**Extensions.** The two formerly bundled add-ons, `pb-bilibili` and
`pb-douyin`, are separate projects in an independent local directory.
They are **not part of Pb** or inputs to its build. Consult their own
[Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0) licenses and vendor
notices. This move does not relicense earlier copies. Chromium's extension
engine and Pb's integration and management code remain in this repository,
subject to their respective licenses.

**Mali linking.** Only the AGPL option carries the removable section 7
[Pb Mali Linking Exception 1.0](LICENSES/Pb-Mali-Linking-Exception-1.0.txt).
It covers ls-jl's own original AGPL contributions in this distribution and
other material expressly authorized by its holders. The designated driver
may remain separately licensed without its source being required solely by
this combination under the grant. Pb modifications, wrappers, shims and build
scripts keep their applicable source and network obligations. Downstream
authors may remove the permission or expressly extend it to their own changes
when authorized. Earlier copies and other contributors' work are not automatically
covered. The base SPDX expression identifies the two choices, not evidence
of the additional permission. The separate written option is unchanged.

**Other platforms and third parties.** No driver rights or exception for
Falcon, kernel modules, firmware, codecs or unrelated libraries are granted.
The permission does not change third-party terms. Check the actual linkage,
third-party permissions, notices and source delivery before distribution.
Private hosting, a separate Pb agreement or public source alone cannot
clear the combination. Do not distribute if obligations conflict (section 12).

## Earlier copies and evidence

An [MIT grant](https://opensource.org/license/mit) validly made for earlier
original code **is not revoked** by this change. Keep that copy and its
notices; its grant does not automatically cover later changes. There is no
separate historical blanket MIT license maintained here for current Pb.

At the author's request, project branch histories were normalized to the
current original-code notice. Rewritten commit IDs are not byte-identical
replacements for snapshots referenced by older binary receipts.
[Original-license fields](chromium/shared/source-origins.json), immutable
provenance fixtures, release indexes and already delivered packages retain
their historical meaning. Do not relabel earlier binaries or rewrite their
manifests. These documents describe licensing scope, not a binary compliance
determination.
