"""Interactive sessions are independent of campaign execution and its journal."""
import argparse
import os
from pathlib import Path
import re
import shutil
import sys

from . import omlx

# Historical journal and ABC campaign identifiers use the protocol version.
# Study protocol version is part of the frozen campaign identity.
VERSION = "1.4.1"
RELEASE = "1.4.2"
CLIENTS = ("claude", "codex", "opencode")
MODELS = {
    "glm": "GLM-4.7-Flash-4bit",
    "glimmer": "Muse-Glimmer-1.5-30B-MLX-4bit",
    "cascade": "Nemotron-Labs-Cascade-3-30B-A3B-MLX-4bit",
}
HELP = """MacBench studies
  macbench study profiles
  macbench study report --profile lite --mode timed
  macbench study plan --model glm --profile lite --mode timed
  macbench study context --tokens 32768 1048576
  macbench study --help

Interactive oMLX sessions
  macbench <claude|codex|opencode> MODEL [PROJECT]
  macbench --model MODEL [PROJECT]                 Claude Code shorthand

  macbench claude glimmer . --offline              Preview without a server
  macbench codex cascade . --check                 Check client and model listing
  macbench opencode glimmer .                      Start an interactive session

MODEL is glm, glimmer, cascade or an exact oMLX ID. PROJECT defaults to the current
folder. Interactive sessions use no benchmark timer, journal or grader."""


def parse(client, argv):
    parser = argparse.ArgumentParser(
        prog="macbench " + client, allow_abbrev=False, description=HELP,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-m", "--model", action="append", help="model alias or exact ID")
    parser.add_argument("parts", nargs="*", metavar="MODEL_OR_PROJECT")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true", help="preview without configuration or network access")
    mode.add_argument("--check", action="store_true", help="verify the client and model listing without inference")
    args = parser.parse_intermixed_args(argv)
    if args.model:
        if len(args.model) != 1:
            parser.error("Choose one model.")
        name = args.model[0]
    elif args.parts:
        name = args.parts.pop(0)
    else:
        parser.error("Choose a model, for example glimmer.")
    if len(args.parts) > 1:
        parser.error("Choose one model and at most one project directory.")
    model = MODELS.get(name.lower(), name)
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.:+@-]*(?:/[A-Za-z0-9_][A-Za-z0-9_.:+@-]*)*", model):
        parser.error("Invalid model ID.")
    project = Path(args.parts[0] if args.parts else ".").expanduser().resolve()
    if not project.is_dir():
        parser.error("Project directory does not exist.")
    return model, project, args


def launch(client, argv):
    model, project, args = parse(client, argv)
    print(f"{client} · {model} · {project}", flush=True)
    if args.offline:
        print("Preview only. No server call or client launch.")
        return 0
    executable = shutil.which(client, path=os.pathsep.join(p for p in os.get_exec_path() if os.path.isabs(p)))
    if not executable:
        raise omlx.ConfigurationError(f"Install {client} and put its executable on PATH.")
    url, key = omlx.verify(model)
    print(f"Verified {url} lists {model}", flush=True)
    if args.check:
        return 0
    command, env = omlx.prepare(client, executable, model, url, key)
    os.chdir(project)
    os.execve(executable, command, env)


def main(argv=None):
    from .. import cli
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "study":
        from ..study import cli as studies
        try:
            return studies.main(argv[1:])
        except (KeyboardInterrupt, Exception) as exc:
            reason = str(exc) if isinstance(exc, (ValueError, RuntimeError, FileNotFoundError)) else type(exc).__name__
            print("HOLD ·", reason[:220], file=sys.stderr)
            return 3
    try:
        if argv and argv[0] in CLIENTS:
            return launch(argv[0], argv[1:])
        if argv and (argv[0] in ("--model", "-m") or argv[0].startswith("--model=")):
            return launch("claude", argv)
    except omlx.ConfigurationError as exc:
        print("macbench:", exc, file=sys.stderr)
        return 3
    except (OSError, RuntimeError):
        print("macbench: Check project access, local configuration and client permissions.", file=sys.stderr)
        return 3
    if not argv or argv == ["-h"] or "--help" in argv or "--version" in argv:
        # The frozen benchmark core retains its original release and evidence metadata.
        if all(arg in ("--help", "-h", "--version", "--json", "--no-color") for arg in argv):
            help_text = f"MacBench {RELEASE}\n\n{HELP}\n\n" + cli.HELP.partition("\n")[2].lstrip()
            usage = RELEASE if "--version" in argv else help_text
            return cli.display(cli.envelope("help", "ready", {"usage": usage}, None), "--json" in argv)
    return cli.main(argv)
