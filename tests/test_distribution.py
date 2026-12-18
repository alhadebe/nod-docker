import copy
import unittest
from scripts.bundle import registry_compose
from scripts.release import parse_release

REV = "a" * 40
IMAGES = {s: f"ghcr.io/alhadebe/nod-{s}@sha256:" + "b" * 64 for s in ("server", "browser", "workspace")}
RELEASE = {"tag_name": "nod-v0.11.1", "draft": False, "prerelease": False,
           "published_at": "2026-12-17T11:43:22Z", "body": f"Source: `{REV}`\n"}
COMPOSE = {"services": {
    "server": {"build": {}, "image": "nod-server:local", "environment": {}, "cap_drop": ["ALL"]},
    "browser": {"build": {}, "image": "nod-browser:local"},
    "workspace": {"build": {}, "image": "nod-workspace:local"},
    "workspace-network": {"image": "nod-workspace:local", "pull_policy": "never", "cap_add": ["NET_ADMIN"]},
    "runtime": {"image": "node:24", "volumes": ["/var/run/docker.sock:/var/run/docker.sock"]},
}, "volumes": {"server-data": None}}


class TestDistribution(unittest.TestCase):
    def test_release(self):
        self.assertEqual(parse_release(RELEASE), ("nod-v0.11.1", REV))

    def test_invalid_release(self):
        for change in ({"draft": True}, {"prerelease": True}, {"tag_name": "main"},
                       {"body": "missing"}, {"body": RELEASE["body"] * 2}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                parse_release(RELEASE | change)

    def test_compose(self):
        result = registry_compose(copy.deepcopy(COMPOSE), IMAGES, REV)
        for service, image in IMAGES.items():
            self.assertNotIn("build", result["services"][service])
            self.assertEqual(result["services"][service]["image"], image)
        self.assertEqual(result["services"]["workspace-network"]["image"], IMAGES["workspace"])
        self.assertEqual(result["services"]["workspace-network"]["cap_add"], ["NET_ADMIN"])
        self.assertEqual(result["services"]["runtime"], COMPOSE["services"]["runtime"])
        self.assertEqual(result["volumes"], COMPOSE["volumes"])
        self.assertEqual(result["services"]["server"]["environment"]["NOD_APP_VERSION"], REV)

    def test_new_build_service_refused(self):
        compose = copy.deepcopy(COMPOSE)
        compose["services"]["other"] = {"build": {}}
        with self.assertRaises(ValueError):
            registry_compose(compose, IMAGES, REV)

    def test_tag_refused(self):
        with self.assertRaises(ValueError):
            registry_compose(copy.deepcopy(COMPOSE), IMAGES | {"server": "ghcr.io/alhadebe/nod-server:latest"}, REV)
