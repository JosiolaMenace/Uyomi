# winget manifest

Manifest for [winget](https://learn.microsoft.com/windows/package-manager/), so that Uyomi installs with
`winget install Uyomi`. It is submitted to [microsoft/winget-pkgs](https://github.com/microsoft/winget-pkgs)
once the release is published (the installer URL must be public).

- Check: `winget validate --manifest packaging\winget`
- Try the install locally: `winget install --manifest packaging\winget`
- Submit: open a pull request to winget-pkgs adding these three files under
  `manifests/j/JosiolaMenace/Uyomi/<version>/`, or use
  [wingetcreate](https://github.com/microsoft/winget-create): `wingetcreate submit packaging\winget`.
- New version: `wingetcreate update JosiolaMenace.Uyomi --version <version> --urls <setup.exe URL> --submit`.
  It updates the version, the URL and the SHA-256 by itself.
