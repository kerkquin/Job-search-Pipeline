#!/usr/bin/env python3
"""Stand-in for the claude CLI in tests."""
import json, os, sys

args = sys.argv[1:]
if args[:2] == ["auth", "status"]:
    st = {"loggedIn": True, "configDirectory": os.environ.get("FAKE_CONFIG_DIR", "/Users/k/.claude"),
          "authMethod": os.environ.get("FAKE_AUTH", "claude.ai")}
    if os.environ.get("FAKE_EMAIL"):
        st["email"] = os.environ["FAKE_EMAIL"]
    print(json.dumps(st))
elif "-p" in args:
    with open(os.environ["FAKE_LOG"], "a") as f:
        f.write("called -p\n")
        f.write("ARGS " + json.dumps(args) + "\n")
        f.write("CWD " + json.dumps({"cwd": os.getcwd(), "files": os.listdir(".")}) + "\n")
    print(open(os.environ["FAKE_OUTPUT"]).read())
else:
    sys.exit(9)
