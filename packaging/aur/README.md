# AUR package `prewarning-bin`

`PKGBUILD` repackages the Arch Linux package attached to each GitHub release,
so Arch, CachyOS and Manjaro users can install and update PreWarning with an
AUR helper:

```
paru -S prewarning-bin
```

## Publishing a release

The AUR repository is separate from this one
(`ssh://aur@aur.archlinux.org/prewarning-bin.git`) and needs an AUR account
with an SSH key. After a release has been published on GitHub:

1. Set `pkgver` in `PKGBUILD` to the release version and `pkgrel` to `1`.
2. Update the checksum and the metadata (needs `pacman-contrib`):

   ```
   updpkgsums
   makepkg --printsrcinfo > .SRCINFO
   ```

3. Test the package: `makepkg -si`.
4. Copy `PKGBUILD` and `.SRCINFO` to the AUR repository, then commit and push.
