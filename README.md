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
uv run claude-sandbox -w ~/path/to/repo   # mounts the folder read-write at /workspace
```

**`-w` is not protected by the VM.** Code in the sandbox can write anything in that
folder, including `.git/config`, `.git/hooks`, Makefiles, package scripts and `.envrc`,
which can then run on your machine, even from a plain `git status`. Check them before
using the folder on the host, or mount a disposable clone. `/`, your home folder and
microsandbox's data folder are refused. One session per sandbox at a time.

The first run installs Claude Code; then use `/login`. The sandbox is kept after you
exit, so the install and the login persist. The login token is stored on the sandbox's
disk, where anything running in that sandbox can read it. `msb list` shows the
sandboxes and `msb remove <name>` deletes one.
