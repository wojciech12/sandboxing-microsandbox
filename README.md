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
