# Backup Components

Everything the tool asks for, with the exact line of code and Microsoft's page. Everything is on by default, except package files.

This list is made from the source code. The build stops if a request is missing from it.

<!--@include: ../parts/generated/stamp.md-->

- `GET` and `POST` requests are sent with `az devops invoke`.
- Names in `{braces}` are the IDs sent with the request.

<!--@include: ../parts/generated/api.md-->

## Not backed up

- Secret values, secure file contents and personal access tokens. Azure DevOps does not return the first two. The token API needs an interactive Entra sign-in.
- Test run results, build artifacts and Cargo package files.
- Repositories that are disabled. These are recorded as errors.
- Installed extensions, billing and audit logs.
