# Code signing for Windows with SignPath

The Windows installers are built unsigned for now. Windows SmartScreen
therefore shows "Windows protected your PC" when they are started, and users
have to choose **More info → Run anyway**.

[SignPath Foundation](https://signpath.org) signs open source projects for
free. The certificate is issued to SignPath Foundation, which then appears as
the publisher, and every release has to be approved by a person in the SignPath
web interface. This guide describes how to apply and how to add signing to the
CI workflow once the project is accepted.

## 1. Check the conditions

The full conditions are at <https://signpath.org/terms>. The ones that need
action for PreWarning:

| Condition | Status for PreWarning |
|---|---|
| OSI-approved license for all components, no proprietary code | LGPL-3.0; the bundled libraries are open source |
| Already released in the form to be signed | Publish at least one release with the unsigned installers first |
| Functionality described on the download page | The README and release pages describe it |
| Multi-factor authentication for all team members, on GitHub and SignPath | Enable it on GitHub before applying |
| A **Code signing policy** section on the home page and release pages | Add it to the README (template below) |
| Roles: authors, reviewers and approvers | With a single maintainer, all three are the repository owner |
| Uninstallation provided | The installers include an uninstaller |
| Privacy policy, or a statement that nothing is sent without the user asking | See the template below |
| Binaries built in a verifiable way on GitHub-hosted runners | CI already builds everything on GitHub-hosted runners |

## 2. Apply

1. Publish a release that includes the unsigned `PreWarning-<version>-setup.exe`.
2. Add the code signing policy section (below) to `README.md`.
3. Fill in the application form at <https://signpath.org/apply>. It asks for
   the repository URL, the download page and the artifacts to sign
   (`PreWarning-<version>-setup.exe`, the `.msi`, and `prewarning.exe` inside
   them).
4. When the project is accepted, SignPath creates an organization for it on
   <https://app.signpath.io> and sends an invitation.

### Code signing policy for the README

```markdown
## Code signing policy

Free code signing provided by [SignPath.io](https://about.signpath.io),
certificate by [SignPath Foundation](https://signpath.org).

- Committers and reviewers: [Christian Lindblom](https://github.com/croister)
- Approvers: [Christian Lindblom](https://github.com/croister)

### Privacy policy

PreWarning only connects to the punch and start list sources you configure
(roc.olresultat.se, an OLA MySQL database or a MeOS Information Server). When
you install a voice in the voice manager, the numbers and a test phrase are
sent to Microsoft's Edge text-to-speech service to create the sound files, and
the test phrase is translated with Google Translate. PreWarning does not
transfer any other information to other networked systems unless specifically
requested by the user or the person installing or operating it.
```

## 3. Set up the SignPath project

In the SignPath web interface:

1. **Trusted build system:** add the predefined *GitHub.com* trusted build
   system to the organization and link it to the project. Install the
   [SignPath GitHub App](https://github.com/apps/signpath) for the
   `croister/prewarning` repository.
2. **Artifact configurations:** create two, because the application must be
   signed before it is packaged into the installers:
   - `app`: the zipped PyInstaller output, signing `prewarning.exe`:

     ```xml
     <artifact-configuration xmlns="http://signpath.io/artifact-configuration/v1">
       <zip-file>
         <pe-file path="prewarning.exe" product-name="PreWarning" product-version="${version}">
           <authenticode-sign/>
         </pe-file>
       </zip-file>
     </artifact-configuration>
     ```

   - `installers`: the Inno Setup installer and the MSI, uploaded unzipped
     (`archive: false`).
   SignPath requires the *product name* and *product version* metadata to be
   enforced; the version comes from the `version` parameter the workflow
   passes.
3. **Signing policy:** create a `release-signing` policy that uses the
   SignPath Foundation certificate and requires approval.
4. **API token:** create a CI user with *submitter* rights on the policy and
   add its API token to the repository as the secret `SIGNPATH_API_TOKEN`
   (**Settings → Secrets and variables → Actions**). Add the organization ID
   as the variable `SIGNPATH_ORGANIZATION_ID`.

## 4. Change the workflow

Only release builds (version tags) should be signed, because each signing
request needs a manual approval. In the Windows build job of
`.github/workflows/ci.yml`:

1. After **Build with PyInstaller**, upload `dist/prewarning` as an artifact
   and submit it with the `app` configuration:

   ```yaml
   - name: Upload unsigned application
     if: runner.os == 'Windows' && startsWith(github.ref, 'refs/tags/v')
     id: unsigned-app
     uses: actions/upload-artifact@v7
     with:
       name: unsigned-app
       path: dist/prewarning
   - name: Sign the application
     if: runner.os == 'Windows' && startsWith(github.ref, 'refs/tags/v')
     uses: signpath/github-action-submit-signing-request@v3
     with:
       api-token: ${{ secrets.SIGNPATH_API_TOKEN }}
       organization-id: ${{ vars.SIGNPATH_ORGANIZATION_ID }}
       project-slug: prewarning
       signing-policy-slug: release-signing
       artifact-configuration-slug: app
       github-artifact-id: ${{ steps.unsigned-app.outputs.artifact-id }}
       wait-for-completion: true
       wait-for-completion-timeout-in-seconds: 3600
       output-artifact-directory: dist/prewarning
       parameters: |
         version: ${{ toJSON(steps.version.outputs.version) }}
   ```

   The step waits until the request is approved in the SignPath web interface;
   approve it within the timeout.
2. Build the installers as now; they then contain the signed `prewarning.exe`.
3. Give the **Upload Windows installer** step an `id`, submit it with the
   `installers` configuration and `skip-decompress: true`, and upload the
   signed installer with `output-artifact-directory` instead of the unsigned
   one.

### The Inno Setup uninstaller

Inno Setup creates the uninstaller `unins000.exe` while compiling, so the
steps above leave it unsigned. To sign it as well, set `SignTool` and
`SignedUninstaller=yes` in `packaging/windows/prewarning.iss` with a command
that submits the file to SignPath and waits for the signed result, for example
the [`Submit-SigningRequest`](https://docs.signpath.io/powershell/Submit-SigningRequest)
PowerShell cmdlet. This adds a second approval per release, so it can wait
until the main signing works.
