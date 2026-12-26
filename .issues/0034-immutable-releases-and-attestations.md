---
id: 34
title: Make releases immutable and prove where the files come from
status: done
labels: [security, ci]
created: 2026-12-23
---

## Summary

A release only has a `.sha256` file beside the installer. Whoever can change the release
can change both, and users have to handle checksums themselves. GitHub can lock a
published release (immutable releases) and sign where a file was built (attestations).

## Proposal

1. **Immutable releases**: the workflow makes a draft, attaches every file, then
   publishes it. The files and the tag cannot change after that, and GitHub adds a
   release attestation (`gh release verify-asset`).
2. **Build attestations**: the workflow signs the installer and the Python packages with
   `actions/attest` (`gh attestation verify`).
3. **PyPI attestations**: PyPI takes them only from Trusted Publishing, so the upload
   moves from the PC to GitHub Actions. No PyPI token is kept on the PC then.

## Found out

- Before this, the installer was attached after the release was published. With
  immutable releases switched on, that would fail.
- The Python packages were built on the PC and attached last. They are now built by the
  workflow, and the same files go to PyPI.
- `actions/attest-build-provenance` is only a wrapper of `actions/attest` since version 4.
- If the build fails, the release stays a draft. Running `installer.yml` again with the
  tag finishes it.
- A published release cannot be repaired. A mistake needs a new version.
- The Windows warning about an unknown publisher stays: that needs a code signing
  certificate.
- Reusable workflows cannot use Trusted Publishing with the PyPI action, so step 3 needs
  its job in the top-level workflow.
- That workflow is `pypi.yml`. `installer.yml` starts it with `workflow_dispatch`, the event
  that also works with `GITHUB_TOKEN`, so a release finished by hand gets there too.
- The environment `pypi` must exist with its reviewer before the first run. GitHub creates a
  missing environment by itself, without any protection.

## Tasks

- [x] Draft, attach, then publish
- [x] Build the Python packages in the workflow
- [x] Attest the installer and the packages
- [x] Documentation (en/ja): how to verify, and the release steps
- [x] Switch on immutable releases in the repository settings (after the merge)
- [x] Workflow for Trusted Publishing to PyPI (`pypi.yml`)
- [x] Publish the first version with it (0.10.0, 2026-12-25)
- [x] Remove `scripts/publish_to_pypi.py`
- [x] Revoke the PyPI token on the PC (2026-12-26)

## 0.10.0 (2026-12-25)

- `installer.yml` started `pypi.yml` by itself. It waited for the approval, then uploaded.
- The files on PyPI have the same SHA-256 as those of the release, and PyPI shows `pypi.yml` as
  their publisher.
- `gh attestation verify` passed for both packages in `pypi.yml`. Not run yet: the same for the
  installer, and `gh release verify-asset`.

## Closed (2026-12-26)

- 0.11.0 went to PyPI the same way.
- The check of a release with both commands was dropped from the tasks: `gh attestation verify`
  for the installer and `gh release verify-asset` have not been run. They will be run if a
  problem with a release comes up.
