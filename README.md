# microsandbox-starter

Configure and run a [microsandbox](https://docs.microsandbox.dev) microVM from Python.

```sh
uv run microsandbox-starter
```

Settings live in `src/microsandbox_starter/config.py` (`SandboxConfig`): image, CPUs,
memory, environment, allowed domains and maximum lifetime. Network access is denied
except for the listed domains. HTTPS to those domains is decrypted and re-encrypted
on the host so the hostname can be checked.

Needs macOS on Apple Silicon, or Linux with KVM.

## How it works

```mermaid
flowchart LR
    subgraph host["Your machine"]
        dockerfile["images/claude-dev/Dockerfile"] -->|"make image"| cache[("microsandbox<br>image cache")]
        launcher["claude-sandbox"]
        repo["Your repository"] -->|"--clone"| clone["Disposable clone"]
    end
    subgraph vm["microVM"]
        claude["Claude Code<br>in /workspace"]
    end
    cache --> claude
    launcher -->|"creates or reuses"| vm
    clone <-->|"mounted"| claude
    claude -->|"HTTPS"| proxy{"Domain on<br>the allow list?"}
    proxy -->|"yes"| net["api.anthropic.com,<br>other allowed domains"]
    proxy -->|"no"| blocked["Blocked"]
```

The image cache is filled by `make image`, or pulled from a registry for the default
`node:24`. `-w` mounts your folder itself instead of a clone.

## Claude Code in a sandbox

```sh
uv run claude-sandbox                     # no access to host files
uv run claude-sandbox --clone ~/path/to/repo   # works in a disposable clone (safest)
uv run claude-sandbox -w ~/path/to/repo   # mounts the folder read-write at /workspace
```

Claude starts in `/workspace` in all three. Without `-w` or `--clone`, that folder is on
the sandbox's own disk.

`--clone` clones the repository into `~/claude-clones`, so Claude never touches your
working copy, untracked files or `.env`. Secrets committed to history are still in the
clone. When you exit, it prints the commands that fetch Claude's commits into a
`claude-work` branch. Don't run git, or open an editor, inside the clone.

**`-w` is not protected by the VM.** Code in the sandbox can write anything in that
folder, including `.git/config`, `.git/hooks`, Makefiles, package scripts and `.envrc`,
which can then run on your machine, even from a plain `git status`. Check them before
using the folder on the host, or mount a disposable clone. `/`, your home folder and
microsandbox's data folder are refused. One session per sandbox at a time.

With the default `node:24` image, the first run installs Claude Code. Then use `/login`. The sandbox is kept after you
exit, so the install and the login persist. The login token is stored on the sandbox's
disk, where anything running in that sandbox can read it. `uv run msb list` shows the
sandboxes and `uv run msb remove <name>` deletes one.

### Customizing the sandbox

`images/claude-dev/Dockerfile` is an Ubuntu 24.04 image with Claude Code, Python 3.13,
uv and git. Edit it to add your own tools. Build it with Podman (or Docker) and load it
into microsandbox, without a registry. On macOS, run `podman machine start` first.

```sh
podman build -t claude-dev images/claude-dev
podman save claude-dev | uv run msb load --tag claude-dev
uv run claude-sandbox --image claude-dev \
  --allow-domain pypi.org --allow-domain files.pythonhosted.org \
  --clone ~/path/to/repo
```

`--allow-domain` opens more of the network; the two above let uv install packages. Code
in the sandbox can send data to any allowed domain. uv keeps the project's environment
in `/opt/venv`, so a mounted `.venv` from your machine is left alone.

Limits of this setup:

- `--allow-domain` takes exact hostnames. Wildcards and URLs are rejected.
- Only Python 3.13 is installed, and the domains above don't let uv download another.
  Change the version in the Dockerfile and rebuild.
- All projects in a sandbox share `/opt/venv`, so `uv sync` in one can remove another's
  packages.
- Use `uv add` or `uv run --with`, not `uv pip install`, which targets `.venv`.

The `Makefile` has shortcuts for these commands (`make` lists them):

```sh
make image                          # build and load; ENGINE=docker for Docker
make claude CLONE=~/path/to/repo    # or MOUNT=, or neither
```

Each image name and domain list gets its own sandbox, with its own `/login`. A sandbox
keeps the image it was created from: after rebuilding, remove it with `uv run msb remove <name>`.

### Keeping the login token out of the sandbox

Run `claude setup-token` on your machine and export the result as
`CLAUDE_CODE_OAUTH_TOKEN` before starting `claude-sandbox`. The sandbox sees only a
placeholder, filled in on requests to `api.anthropic.com`. Code there can still use the
token, so revoke it when you are done. It is stored in the macOS Keychain under
`dev.microsandbox.managed-secret`. `msb remove` deleted it in our tests; check Keychain
Access afterwards. A changed token needs the sandbox removed and recreated.

## Documentation

- [microsandbox docs](https://docs.microsandbox.dev)
- [microsandbox for AI agents, including MCP setup](https://docs.microsandbox.dev/getting-started/agents)
- [microsandbox MCP server](https://github.com/superradcompany/microsandbox-mcp)

## License

[Apache-2.0](LICENSE)
