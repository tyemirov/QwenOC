# Repository Policy Sections

## Selected Manifest Contract

Apply this section when the task changes or validates a selected application manifest.

- Keep the selected application manifest versionless.
- Keep `owner`, `release`, and `resources` as the current baseline fields.
- Each later gateway must accept every manifest that an earlier versionless gateway accepted.
- Keep each accepted field name, type, requirement, and function.
- A field added to an existing shape must be optional.
- A field added to an existing shape must have one canonical default.
- Normalize that default before manifest identity calculation.
- Add a resource kind only with one closed shape.
- Reject unknown fields and `schema_version`.

## Static Website Hosting

Apply this section to deployment or publication work for a browser frontend.

- Use GitHub Pages as the production host for each deployable browser frontend.
- Declare the browser frontend with a `github_pages` resource in `.mprlab/deploy/resources.yml`.
- Use `gh-pages` as the publication branch.
- The GitHub Pages repository can differ from the application repository.
- Keep API and service routes on hostnames that differ from the website hostname.
- Reserve the GitHub Pages domain and its `www` hostname for GitHub Pages.
- Treat a container as an artifact source only when its static output goes to GitHub Pages.
- Verify publication through the public website and `/.mprlab-release.json`.
- Run the Governor check after each selected manifest change and before each release, publish, or deploy operation.

## Gateway Lifecycle Execution

Use the lifecycle commands and Gateway contract documented by this repository.
Keep release, publication, deployment, and live acceptance as separate results.
Use Gateway v9 conventions only when the repository has explicitly adopted that contract.
A governance refresh does not authorize a lifecycle or manifest migration.

## Manifest Environment Resolution

Use only the configuration and credential sources documented by the current repository commands and selected manifest.
Preserve their declared input precedence and keep private values outside public output.
Apply `environment.source` resolution only when the repository has explicitly adopted that manifest contract.
This guidance update does not select a new environment-field shape or credential path.

## Native Preparation Authority

Use the native preparation and build commands documented by this repository.
Preserve application identity, dependency and toolchain requirements, signing inputs, and command results.
Apply a new shared native-preparation record contract only when explicitly adopted.
Use simulators, emulators, and automated browsers as sufficient device acceptance environments.

## Gateway Credential Inputs

Use manifest-owned credential resolution when the current selected manifest contract declares that responsibility.
For other operations, use only the credential sources documented by the current command.
Apply the general Credential Discovery gate in `POLICY.md` and the global sign-in preparation rules.

## Single Manifest Authority

Follow this repository's documented production deployment-specification authority and preserve its current manifest shape.
Keep local orchestration separate from production lifecycle inputs.
Use `.mprlab/deploy/resources.yml` as the sole specification only where the repository has already selected that contract.
A migration to another deployment contract requires a task that authorizes that change.

## Repository CI Requirements

Implementation and shared-contract changes require final full CI. Use equivalent passing pull request CI for the same state or run the repository CI target locally.
For read-only audits, use source inspection. For documentation-only changes, run the applicable document and repository checks. For changes confined to `.mprlab/`, run the Governor consistency check and `git diff --check`, and review changed prose.
