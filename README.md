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

## Claude Code in a sandbox

```sh
uv run claude-sandbox                     # no access to host files
uv run claude-sandbox --clone ~/path/to/repo   # works in a disposable clone (safest)
uv run claude-sandbox -w ~/path/to/repo   # mounts the folder read-write at /workspace
```

`--clone` clones the repository into `~/claude-clones`, so Claude never touches your
working copy, untracked files or `.env`. Secrets committed to history are still in the
clone. When you exit, it prints the commands that fetch Claude's commits into a
`claude-work` branch. Don't run git, or open an editor, inside the clone.

**`-w` is not protected by the VM.** Code in the sandbox can write anything in that
folder, including `.git/config`, `.git/hooks`, Makefiles, package scripts and `.envrc`,
which can then run on your machine, even from a plain `git status`. Check them before
using the folder on the host, or mount a disposable clone. `/`, your home folder and
microsandbox's data folder are refused. One session per sandbox at a time.

The first run installs Claude Code; then use `/login`. The sandbox is kept after you
exit, so the install and the login persist. The login token is stored on the sandbox's
disk, where anything running in that sandbox can read it. `msb list` shows the
sandboxes and `msb remove <name>` deletes one.

### Keeping the login token out of the sandbox

Run `claude setup-token` on your machine and export the result as
`CLAUDE_CODE_OAUTH_TOKEN` before starting `claude-sandbox`. The sandbox sees only a
placeholder, filled in on requests to `api.anthropic.com`. Code there can still use the
token, so revoke it when you are done. It is stored in the macOS Keychain under
`dev.microsandbox.managed-secret`. `msb remove` deleted it in our tests; check Keychain
Access afterwards. A changed token needs the sandbox removed and recreated.

## Example: one policy language with OPA

- `policy/org.rego`: approved domains, images and limits.
- `policy/sandbox.rego`: generates a sandbox config from a profile and checks it.

Needs [OPA](https://www.openpolicyagent.org/docs) 1.x (`brew install opa`).

```sh
opa check --strict policy && opa test policy     # test the rules
uv run policy-sandbox python-deps                # or: offline
```

This is an example. `claude-sandbox` does not use these policies, and anyone who can run
`msb` directly can bypass them.

## Documentation

- [microsandbox docs](https://docs.microsandbox.dev)
- [microsandbox for AI agents, including MCP setup](https://docs.microsandbox.dev/getting-started/agents)
- [microsandbox MCP server](https://github.com/superradcompany/microsandbox-mcp)

## License

[Apache-2.0](LICENSE)
