# Privacy

No-git is designed to operate locally by default. It does not send data to external services.

- **Local-first:** State, derived artifacts, and audit reports are stored in your repository.
- **VCS interactions:** Only git commands are executed against your repository; no network calls are made unless you push/pull via git.
- **CI usage:** Running `nogit verify` in CI reads repository contents and runs your configured tests; ensure secrets in your repo are appropriately managed.

If you integrate third-party services (e.g., hosting your repo on GitHub), their privacy policies apply separately.
