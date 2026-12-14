# Copyright (c) 2026 ls-jl.
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#
# 本文件是 Pb 项目的一部分。
# 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
#
# This file is part of Pb.
# Choose GNU AGPL version 3 only, or separate written authorization
# from the applicable rightsholder(s), limited to the rights expressly granted.
#
# 第三方材料仍适用其原有许可。
# Third-party materials remain under their respective licenses.
"""Read-only evidence checks, never an ownership finding or authorization grant."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

if __package__:
    from . import audit_chromium_attribution as bsd
    from . import license_headers as headers
else:
    import audit_chromium_attribution as bsd
    import license_headers as headers


ROOT = Path(__file__).resolve().parents[1]
REGISTER = 'docs/licensing/contributor-rights.json'
CONTRIBUTIONS = 'docs/licensing/contribution-register.json'
POLICY_BASE = headers.REVISION
CURRENT_POLICY = {
    'CLA.md', 'CONTRIBUTING.md', 'COPYRIGHT', 'LICENSING.md',
    'docs/licensing/alternative-license-policy.md',
    'docs/licensing/alternative-license-template.md',
}
SURVEY = 'docs/licensing/chromium-attribution.json'
SURVEY_REVISION = '5717a109f1c5d1d4f0ff45648a9956dc91396058'
INVENTORY = 'docs/licensing/copyright-scope.json'
EVIDENCE = {
    'CLA.md', 'CONTRIBUTING.md', 'COPYRIGHT', 'LICENSING.md',
    'docs/licensing/alternative-license-policy.md',
    'docs/licensing/alternative-license-template.md', SURVEY,
    'docs/licensing/penchat-scope.json', 'docs/licensing/historical-releases.json',
    'chromium/shared/source-origins.json',
    'LICENSES/Pb-Mali-Linking-Exception-1.0.txt', 'chromium/embedder/LICENSE',
}
SCOPE = {
    'selection': 'Exactly the 12 owner-review paths in the frozen 221-file BSD survey',
    'portions': 'undetermined; whole-file evidence is not a whole-file grant',
    'later_changes': 'excluded', 'unlisted_paths': 'excluded',
}
BOUNDARY = {
    'ownership': 'unconfirmed', 'historical_inbound_authority': 'unconfirmed',
    'alternative_outbound_authorization': 'not-granted-by-this-register',
    'mali_exception_authority': 'unconfirmed',
    'existing_public_licenses': 'preserved', 'automatic_authorization': False,
}
PENDING = {
    'status': 'unconfirmed', 'holder': None, 'authority_record': None,
    'authorized_uses': [],
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_bytes(path):
    name = PurePosixPath(path)
    require(not name.is_absolute() and '..' not in name.parts and str(name) == path,
            'Unsafe evidence path: ' + path)
    local = ROOT / path
    require(local.resolve().is_relative_to(ROOT.resolve()), 'Evidence escapes repository: ' + path)
    return local.read_bytes()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(['git', '--no-optional-locks', *args], cwd=ROOT)


def blob(revision, path):
    return git('show', revision + ':' + path)


def load_register():
    return json.loads(read_bytes(REGISTER))


def contribution_index(record):
    require(isinstance(record, dict) and set(record) == {'schema_version', 'entries'}
            and type(record['schema_version']) is int and record['schema_version'] == 1
            and isinstance(record['entries'], list), 'Invalid contribution register')
    index = {}
    for row in record['entries']:
        require(isinstance(row, dict) and set(row) == {
            'path', 'scope', 'commit', 'evidence', 'status'}, 'Invalid contribution fields')
        require(all(isinstance(v, str) and v and v == v.strip() and v.isprintable()
                    for v in row.values()), 'Expected nonempty contribution fields')
        path, commit = row['path'], row['commit']
        name = PurePosixPath(path)
        require(name.parts and not name.is_absolute() and '..' not in name.parts
                and str(name) == path and '\\' not in path, 'Invalid contribution path')
        require(re.fullmatch(r'[0-9a-f]{40}', commit), 'Invalid contribution commit')
        require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,95}', row['evidence']),
                'Expected private evidence reference')
        require(row['scope'] in ('core', 'independent-test', 'independent-doc')
                and row['status'] in ('author-verified', 'cla-verified', 'agpl-only', 'unverified'),
                'Unknown contribution scope or status')
        if row['status'] == 'agpl-only':
            require(headers.independent_scope(path)==row['scope'], 'AGPL-only outside independent docs/tests')
        key = (path, commit)
        require(key not in index, 'Duplicate contribution: ' + path)
        require(commit in path_changes(path), 'Commit did not integrate this path: ' + path)
        index[key] = row
    return index


def path_changes(path):
    # Record the integration commit, including merge resolutions, not branch tips.
    return git('log', '--first-parent', '--format=%H', '--no-renames',
               POLICY_BASE + '..HEAD', '--', ':(literal)' + path).decode().splitlines()


def check(record):
    require(set(record) == {'schema_version', 'mode', 'review_revision', 'scope',
                            'boundary', 'evidence_sha256', 'frozen_evidence_sha256',
                            'authorizations', 'priority'},
            'Unexpected register fields')
    require(type(record['schema_version']) is int and record['schema_version'] == 1,
            'Unsupported register version')
    require(record['mode'] == 'pending-review-only', 'This register cannot approve grants')
    require(record['scope'] == SCOPE, 'Review scope changed')
    require(record['boundary'] == BOUNDARY, 'Authorization boundary changed')
    require(record['authorizations'] == [], 'No executed authorizations reviewed in this register')
    revision = record['review_revision']
    require(isinstance(revision, str) and re.fullmatch(r'[0-9a-f]{40}', revision),
            'Expected immutable review revision')
    require(git('rev-parse', revision + '^{commit}').decode().strip() == revision,
            'Review revision is not a commit')
    require(subprocess.run(['git', '--no-optional-locks', 'merge-base', '--is-ancestor',
                            revision, 'HEAD'], cwd=ROOT, check=False).returncode == 0,
            'Review revision is not in current history')
    evidence = record['evidence_sha256']
    require(set(evidence) == EVIDENCE, 'Evidence set changed')
    bodies = {}
    current = json.loads(read_bytes(INVENTORY))['files']
    for path, sha in evidence.items():
        bodies[path] = blob(revision, path)
        require(digest(bodies[path]) == sha, 'Evidence not bound to review revision: ' + path)
        data = read_bytes(path)
        if path in CURRENT_POLICY:
            require(digest(data) == current[path]['sha256'], 'Stale working-tree evidence: '+path)
            data = headers.historical(path, data)
            if path == 'CONTRIBUTING.md':
                data = data.removeprefix(headers.header(path).encode())
        require(digest(data) == sha, 'Stale working-tree evidence: ' + path)

    contributions = contribution_index(json.loads(read_bytes(CONTRIBUTIONS)))

    frozen_evidence = record['frozen_evidence_sha256']
    require(set(frozen_evidence) == {INVENTORY}, 'Frozen evidence set changed')
    # The final generated inventory may include this register. Never hash that live file.
    for path, sha in frozen_evidence.items():
        bodies[path] = blob(revision, path)
        require(digest(bodies[path]) == sha, 'Frozen evidence mismatch: ' + path)

    survey = json.loads(bodies[SURVEY])
    inventory = json.loads(bodies[INVENTORY])
    frozen = json.loads(blob(SURVEY_REVISION, SURVEY))
    require(survey == frozen, 'Frozen BSD survey changed')
    require(survey['base'] == bsd.BASE and survey['total'] == len(survey['files']) == 221,
            'Expected frozen 221-file survey')
    require(dict(Counter(row['decision'] for row in survey['files'].values())) == survey['decisions'],
            'Survey decision counts changed')
    selected = {p: r for p, r in inventory['files'].items() if r['group'] in bsd.GROUPS}
    require(set(selected) == set(survey['files']), 'BSD inventory coverage changed')
    drift = []
    for path, old in survey['files'].items():
        current = selected[path]
        require(current['group'] == old['group'] and current['sha256'] == old['sha256']
                and current['bsd_survey'] == old['decision']
                and current['bsd_notice'] == 'chromium/embedder/LICENSE',
                'BSD inventory no longer matches survey: ' + path)
        require(digest(blob(bsd.BASE, path)) == old['sha256'], 'Frozen BSD source changed: ' + path)
        require(digest(blob(revision, path)) == old['sha256'], 'BSD review snapshot changed: ' + path)
        try:
            sha = digest(read_bytes(path))
        except FileNotFoundError:
            sha = None
        if sha != old['sha256']:
            drift.append(dict(path=path, frozen_sha256=old['sha256'], current_sha256=sha,
                              status='not-reviewed-at-current-bytes'))
    require(digest(bodies['chromium/embedder/LICENSE']) == survey['license_sha256'],
            'BSD notice changed')

    priority = record['priority']
    require(isinstance(priority, list) and len(priority) == 12, 'Expected 12 priority entries')
    expected = {p: r for p, r in survey['files'].items() if r['decision'] == 'owner-review'}
    names = [row['path'] for row in priority]
    require(len(set(names)) == len(names) and set(names) == set(expected),
            'Priority paths missing, duplicated or broadened')
    # Reuse the survey history parser. Empty merge records are not path revisions.
    history = bsd.history(names)
    results = []
    for row in priority:
        path = row['path']
        old = expected[path]
        require(set(row) == {'path', 'sha256', 'case', 'introduced', *PENDING},
                'Unexpected priority fields: ' + path)
        require(all(row[key] == value for key, value in PENDING.items()),
                'Unconfirmed rights cannot become a grant: ' + path)
        require(all(row[key] == old[key] for key in ('sha256', 'case', 'introduced')),
                'Priority scope differs from frozen evidence: ' + path)
        changes = history[path]
        require(len(changes) == old['revisions'] and changes[-1][0] == row['introduced']
                and changes[0][0] == old['last_change'], 'Path history changed: ' + path)
        require(digest(blob(bsd.BASE, path)) == row['sha256'], 'Frozen source mismatch: ' + path)
        require(not git('log', '--format=%H', '--no-renames', bsd.BASE + '..' + revision,
                        '--', path).strip(), 'Later path revisions require review: ' + path)
        case = survey['cases'][row['case']]
        context = case['local_context']
        require(context and blob(bsd.BASE, context) == blob(revision, context),
                'Priority context changed: ' + path)
        marker = blob(bsd.BASE, path).decode().splitlines()[old['line'] - 1]
        require(old['marker'] in marker, 'Priority marker changed: ' + path)
        results.append(dict(path=path, status='unconfirmed', sha256=row['sha256'],
                            introduced=row['introduced'], history_revisions=len(changes),
                            local_evidence=context, marker_line=old['line'],
                            upstream_comparators=case['upstream']))
    from capsule_origin import approved
    from license_headers import native_review, native_header_change, scoped_review, snapshot_change
    corrected=approved(ROOT)
    reviewed=native_review()
    mixed=scoped_review()
    for name, entry in mixed.items():
        require(entry['before']==survey['files'][name]['sha256'], 'Wrong mixed origin: '+name)
        data=headers.historical(name,read_bytes(name))
        require(snapshot_change(name,data)[0]==data, 'Expected preserved BSD and scoped notice: '+name)
    for name,entry in reviewed.items():
        require(entry['before']==survey['files'][name]['sha256'], 'Wrong historical hash: '+name)
        data=headers.historical(name,read_bytes(name))
        require(native_header_change(name,data)[0]==data, 'Expected reviewed native header: '+name)
    for row in results:
        if row['path'] in corrected:
            row.update(status='reviewed-pb-capsule', current_sha256=corrected[row['path']],
                       authority_record='docs/licensing/capsule-origin-20261214.json')
        elif row['path'] in reviewed:
            row.update(status='reviewed-pb-native',current_sha256=headers.live_hash(row['path'],reviewed[row['path']]['after']),
                       authority_record='docs/licensing/native-bsd-review.json')
    accounted = set(corrected) | set(reviewed) | set(mixed)
    for name, item in headers.bsd_closeout()['retained'].items():
        require(digest(read_bytes(name)) == headers.live_hash(name,item['before']),
                'Retained BSD input changed: '+name)
        accounted.add(name)
    drift=[row for row in drift if row['path'] not in accounted]
    return dict(evidence_consistent=True, rights_confirmed=False, authorization_granted=False,
                contribution_entries=len(contributions), bsd_files_checked=221, frozen_priority_entries=12,
                priority_unconfirmed=sum(row['status']=='unconfirmed' for row in results),
                current_native_reviewed=len(reviewed),
                current_mixed_reviewed=len(mixed),
                current_capsule_reviewed=len(corrected),
                historical_authority='unconfirmed', authorizations_reviewed=0,
                working_tree_drift=drift, priority=results)


def draft_schedule(paths):
    """Prepare evidence for section 2; never issue a grant or expand a directory."""
    revision = git('rev-parse', 'HEAD').decode().strip()
    inventory = blob(revision, INVENTORY)
    files = json.loads(inventory)['files']
    working = json.loads(read_bytes(INVENTORY))['files']
    register = read_bytes(CONTRIBUTIONS)
    contributions = contribution_index(json.loads(register))
    if revision != POLICY_BASE:
        require(git('merge-base', POLICY_BASE, revision).decode().strip() == POLICY_BASE,
                'Policy baseline outside history')
        require(blob(revision, CONTRIBUTIONS) == register, 'Commit contribution review first')
    # An author may document their own rights without a self-CLA. Neither the
    # Git identity nor a header revision establishes that authority.
    blocked = {path for (path, _), row in contributions.items()
               if row['status'] not in ('cla-verified', 'author-verified')}
    selected = {}
    for name in paths:
        require(name in files and name not in selected, 'Expected unique, listed source path: '+name)
        require(name not in blocked, 'AGPL-only or unverified contribution: ' + name)
        require(all((name, commit) in contributions for commit in path_changes(name)),
                'Missing contribution review: ' + name)
        row = files[name]
        require(working.get(name)==row, 'Commit changed scope first: '+name)
        group = row['group']
        require(group in ('pb-original','pb-contributions-only'), 'Excluded material: '+name)
        require(digest(blob(revision,name)) == row['sha256'] == digest(read_bytes(name)),
                'Unreviewed source bytes: '+name)
        portions = row.get('pb_scope')
        if group == 'pb-contributions-only':
            require(portions, 'Need a separately reviewed symbol list: '+name)
        selected[name] = dict(sha256=row['sha256'], review_locations=portions or ['original Pb code only'],
                              holder=None, authority_evidence=None, authorized_uses=[])
    require(selected, 'Empty draft')
    return dict(status='unsigned-review-draft', revision=revision, inventory_sha256=digest(inventory),
                contribution_register_sha256=digest(register),
                files=selected, authorization_granted=False, unlisted_and_third_party='excluded',
                previous_grants='preserved', mali_linking_exception_included=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json', action='store_true', help='Print evidence results to stdout')
    parser.add_argument('--draft-path', action='append', help='Exact tracked path for an unsigned scope draft; repeatable')
    parser.add_argument('--require-confirmed', action='store_true',
                        help='Exit 2 for pending rights; never treat evidence checks as clearance')
    args = parser.parse_args(argv)
    try:
        result = check(load_register())
        if args.draft_path:
            result = draft_schedule(args.draft_path)
    except (ValueError, KeyError, TypeError, IndexError, OSError, subprocess.SubprocessError) as error:
        print('Rights evidence check failed: ' + str(error), file=sys.stderr)
        return 1
    if args.json or args.draft_path:
        print(json.dumps(result, indent=2, ensure_ascii=True))
    else:
        print('Frozen evidence: 221 BSD files; current capsule review:', result['current_capsule_reviewed'],
              '; native review:', result['current_native_reviewed'],
              '; scoped additions:', result['current_mixed_reviewed'],
              '; remaining unconfirmed:', result['priority_unconfirmed'])
        for row in result['working_tree_drift']:
            print('Current bytes NOT REVIEWED: ' + row['path'])
    return 2 if args.require_confirmed else 0


if __name__ == '__main__':
    sys.exit(main())
