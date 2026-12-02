"""Run a whole backup against Microsoft's published routes.

tests/fixtures/routes.json is what Azure DevOps returns for OPTIONS /_apis. This
file copies how ``az devops invoke`` picks a route, so a wrong name, a missing
parameter or a parameter that would be silently ignored fails the test.
"""

import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import azcli
import config
import orchestrator

ROUTES = json.loads((Path(__file__).parent / "fixtures" / "routes.json").read_text())


def resolve(cmd):
    """Return (host, path, query, body) as the az extension would send it."""
    def values(flag):
        out = {}
        if flag in cmd:
            for arg in cmd[cmd.index(flag) + 1:]:
                if arg.startswith("--"):
                    break
                key, value = arg.split("=", 1)
                out[key] = value
        return out

    def one(flag):
        return cmd[cmd.index(flag) + 1] if flag in cmd else ""

    area, resource = one("--area").lower(), one("--resource").lower()
    version = float(one("--api-version").replace("-preview", ""))
    route, best = None, 0.0
    for host, r_area, r_res, template, maximum in ROUTES:
        if (r_area.lower(), r_res.lower()) == (area, resource) and float(maximum) > best and version >= best:
            route, best = (host, r_area, r_res, template), float(maximum)
    if not route:
        raise AssertionError(f"No such resource: {area}/{resource}")
    host, r_area, r_res, template = route
    params = values("--route-parameters")
    names = set(re.findall(r"\{\*?(\w+)\}", template))
    ignored = set(params) - names
    if ignored:
        raise AssertionError(f"{area}/{resource}: {ignored} ignored by {template}")
    params.update(area=r_area, resource=r_res)
    parts = []
    for part in template.split("/"):
        missing = [n for n in re.findall(r"\{\*?(\w+)\}", part) if n not in params]
        if missing and part.startswith("{"):
            continue
        if missing:
            raise AssertionError(f"{area}/{resource}: missing {missing}")
        parts.append(re.sub(r"\{\*?(\w+)\}", lambda m: params[m.group(1)], part))
    body = json.loads(Path(one("--in-file")).read_text()) if "--in-file" in cmd else None
    return host, "/".join(parts).lower(), values("--query-parameters"), body


# Path pattern -> response. Every pattern was checked against the REST 7.2 docs.
P = r"my proj/_apis/"
T = r"my proj/t1/_apis/work/"
V = {
    r"_apis/graph/users": [{"descriptor": "u"}],
    r"_apis/graph/groups": [{"descriptor": "g1", "displayName": "G"}],
    r"_apis/graph/serviceprincipals": [],
    r"_apis/graph/memberships/g1": [{"memberDescriptor": "u", "containerDescriptor": "g1"}],
    r"_apis/distributedtask/pools": [], r"_apis/hooks/subscriptions": [], r"_apis/notification/subscriptions": [],
    r"_apis/work/processes": [{"typeId": "p1", "name": "Agile"}],
    r"_apis/work/processes/p1/workitemtypes": [{"referenceName": "X.Bug"}],
    r"_apis/work/processes/p1/(fields|behaviors)": [], r"_apis/work/processes/p1/workitemtypes/x.bug/rules": [],
    r"_apis/securitynamespaces": [{"name": "Git", "namespaceId": "n1"}],
    r"_apis/accesscontrollists/n1": [{"token": "repoV2"}],
    r"_apis/packaging/feeds": [{"id": "f0", "name": "org"}, {"id": "f1", "name": "x", "project": {"id": "p"}}],
    P + r"packaging/feeds": [{"id": "f1", "name": "x", "project": {"id": "p"}}],
    r"(my proj/)?_apis/packaging/feeds/f[01]/(permissions|retentionpolicies|views|packages)": [],
    P + r"wit/classificationnodes/(areas|iterations)": {"name": "root"},
    r"_apis/projects/pid/teams/t1/members": [],
    P + r"policy/configurations": [], P + r"git/repositories/r1/refs": [{"name": "refs/heads/main"}],
    P + r"wit/queries": [{"id": "q1", "hasChildren": True, "children": [{"id": "q2", "hasChildren": True}]}],
    P + r"wit/queries/q2": {"id": "q2", "hasChildren": True, "children": [{"id": "q3", "wiql": "SELECT"}]},
    P + r"wit/(tags|fields)": [], P + r"work/plans": [], P + r"work/processconfiguration": {"a": 1},
    P + r"wit/wiql": {"workItems": [{"id": 7}]},
    P + r"wit/workitemsbatch": [{"id": 7, "rev": 1, "fields": {}, "relations": []}],
    P + r"wit/workitems/7/revisions": [{"rev": 1}], P + r"wit/workitems/7/comments": {"comments": [{"text": "hi"}]},
    P + r"wit/recyclebin": [{"id": 9}],
    T + r"(teamsettings|teamsettings/teamfieldvalues)": {"a": 1}, T + r"boards": [{"id": "b1", "name": "Stories"}],
    T + r"boards/b1": {"columns": [1]}, T + r"teamsettings/iterations": [{"id": "i1", "name": "S1"}],
    T + r"teamsettings/iterations/i1/capacities": {"teamMembers": []},
    P + r"build/definitions": [{"id": 3, "revision": 2}], P + r"build/definitions/3": {"id": 3, "revision": 2, "process": {}},
    P + r"release/definitions": [{"id": 4}], P + r"release/definitions/4": {"id": 4},
    P + r"distributedtask/(environments|securefiles|taskgroups|queues)": [],
    P + r"distributedtask/variablegroups": [{"variables": {"k": {"isSecret": True, "value": "hunter2"}}}],
    P + r"serviceendpoint/endpoints": [], P + r"build/builds": [{"id": 5}], P + r"build/builds/5/logs": [{"id": 1}],
    P + r"git/pullrequests": [{"pullRequestId": 6, "status": "active", "repository": {"id": "r1"}}],
    P + r"git/pullrequests/6": {"pullRequestId": 6, "status": "active"},
    P + r"git/repositories/r1/pullrequests/6/(threads|workitems|labels|iterations)": [],
    r"my proj/(t1/)?_apis/dashboard/dashboards": [{"id": "d1", "name": "D", "dashboardScope": "project_Team", "groupId": "t1"}],
    r"my proj/t1/_apis/dashboard/dashboards/d1": {"id": "d1", "widgets": [{"name": "w"}]},
    P + r"wiki/wikis": [{"id": "w1", "name": "My.wiki", "type": "projectWiki", "repositoryId": "w1"}],
    P + r"wiki/wikis/w1/pages": {"path": "/", "content": "hi"},
    P + r"testplan/(configurations|variables)": [], P + r"testplan/plans": [{"id": 8, "name": "TP"}],
    P + r"testplan/plans/8/suites": [{"id": 10}], P + r"testplan/plans/8/suites/10/(testcase|testpoint)": [],
}


class FakeAzure:
    def __init__(self):
        self.seen = []

    def __call__(self, cmd, **_):
        if cmd[1:4] == ["devops", "project", "list"]:
            return {"value": [{"name": "My Proj", "id": "pid"}]}
        if cmd[1:4] == ["devops", "project", "show"]:
            return {"name": "My Proj", "id": "pid"}
        if cmd[1:4] == ["devops", "team", "list"]:
            return [{"id": "t1", "name": "Team One", "projectId": "pid"}]
        if cmd[1:3] == ["repos", "list"]:
            return [{"id": "r1", "name": "Repo", "remoteUrl": "https://x", "defaultBranch": "refs/heads/main"}]
        host, path, query, body = resolve(cmd)
        self.seen.append((host, path, query, body))
        if "--out-file" in cmd:
            Path(cmd[cmd.index("--out-file") + 1]).write_text("log")
            return ""
        for pattern, reply in V.items():
            if re.fullmatch(pattern, path):
                reply = json.loads(json.dumps(reply))
                return {"value": reply} if isinstance(reply, list) else reply
        raise AssertionError(f"Not a checked request: {path}")


class TestWholeBackup(unittest.TestCase):
    def test_every_request_is_valid_and_nothing_fails(self):
        fake = FakeAzure()
        with tempfile.TemporaryDirectory() as tmp, patch("azcli._run_az", fake), \
                patch("azcli.ensure_devops_extension"), patch("azcli.configure_defaults"), \
                patch("azcli.git_clone") as clone, patch("orchestrator.signal.signal"), patch.dict(os.environ):
            cfg = config.BackupConfig(org_url="https://dev.azure.com/o", pat="p", output_dir=tmp)
            code = orchestrator.run_backup(cfg)
            errors = [line for f in Path(tmp).rglob("errors.jsonl") for line in f.read_text().splitlines()]
            self.assertEqual(errors, [])
            self.assertEqual(code, 0)
            text = "".join(f.read_text() for f in Path(tmp).rglob("*.json"))
            self.assertNotIn("hunter2", text)
            for expected in ("SELECT", "memberDescriptor", "repoV2", "widgets"):
                self.assertIn(expected, text)
            # Same data in a live check: everything that can be compared matches.
            from verify import verify_backup
            report = verify_backup(next(Path(tmp).glob("*/o/*")), cfg.org_url)
            bad = [r for r in report.results if r.status in ("fail", "error") and r.category != "git"]
            self.assertEqual(bad, [])
        self.assertEqual(clone.call_count, 2)  # repository and wiki
        hosts = {p: h for h, p, _, _ in fake.seen}
        self.assertEqual(hosts["my proj/_apis/release/definitions"], "vsrm")
        queries = {p: q for _, p, q, _ in fake.seen}
        self.assertEqual(queries["my proj/_apis/git/pullrequests"]["searchCriteria.repositoryId"], "r1")
        self.assertEqual(queries["_apis/graph/memberships/g1"]["direction"], "down")


if __name__ == "__main__":
    unittest.main()
