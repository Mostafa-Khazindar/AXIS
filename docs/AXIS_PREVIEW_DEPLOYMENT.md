# AXIS Web public preview deployment

This workflow keeps the unified `AXIS` repository private and publishes only an
allowlisted browser artifact to the separate public repository `axis-preview`.
The private repository remains the single source of truth.

## Initial GitHub configuration

1. Create `malzobaidy0-boop/axis-preview` as a public, empty repository. Do not
   initialize it with a README, source files, datasets, or Git history copied
   from AXIS.
2. Create a fine-grained token named `AXIS_PREVIEW_TOKEN` with access only to
   `axis-preview` and `Contents: Read and write`. Store it as an Actions secret
   in the private AXIS repository. Set an expiry and rotate it; never put it in
   source files or logs. A GitHub App installation token is a stronger future
   alternative.
3. Enable GitHub Pages in `axis-preview` using the `gh-pages` branch and the
   repository root. The stable URL will be
   `https://malzobaidy0-boop.github.io/axis-preview/`.
4. Run **Actions → Publish AXIS Web Preview** manually from the approved source
   ref. Review the uploaded artifact and the test results before dispatching a
   publication. This manual dispatch is the initial approval gate.

GitHub Free does not provide required-reviewer environment protection for
private repositories. The workflow therefore does not declare a protected
environment that could block publication unexpectedly. Manual dispatch and
artifact review remain mandatory. A protected environment can be restored if
the repository is moved to a plan that supports it.

GitHub Pages can publish a public site from a private repository only where the
account plan supports Pages for private repositories. This design avoids that
dependency: only `axis-preview` is public, while AXIS source remains private.

## Release automation

The workflow is manual-only at first. After the artifact review process is
validated, add an approved tag trigger such as `axis-web-v*`, restrict the
workflow to signed or otherwise reviewed release tags, and keep manual
dispatch available for rollback and emergency releases.

## Sanitization boundary

`web/ci/build-public-preview.mjs` copies an explicit allowlist from
`web/public`. It includes only the browser runtime, required model/runtime
assets, and non-participant W1 reference fixtures. It excludes Desktop code,
academic documents, datasets, participant records, credentials, internal test
pages, logs, Git history, and development tooling. The generated artifact is
not a source checkout.

The current preview remains labeled **Public Preview V0.1**. Research features
are under development, webcam processing is local, and no participant results
are uploaded or collected by this deployment workflow.
