# Dependencies

<!--@include: ../parts/generated/stamp.md-->

## Backup tool

The tool includes no other packages. It needs these on your computer:

<!--@include: ../parts/generated/external.md-->

These have their own dependencies, which we do not control.

## Programs it starts

Every command the backup and restore tools run. `...` is a value filled in at run time.

<!--@include: ../parts/generated/programs.md-->

Package files are the only data downloaded without these programs. See [that function](src:azcli.http_download).

## Dashboard (optional)

Installed only if you set up the dashboard. These versions were resolved for our lock file. Your Azure deployment uses `requirements.txt`, so it may install newer ones.

::: details Show the packages
<!--@include: ../parts/generated/deps-dashboard.md-->
:::

The dashboard also uses the Azure Functions runtime and the Azure services you connect.

## Website

Used only to build these pages. Not part of the tool.

::: details Show the packages
<!--@include: ../parts/generated/deps-website.md-->
:::

## Release build

Used only to build a release. Not part of the tool.

::: details Show the packages
<!--@include: ../parts/generated/deps-build.md-->
:::

GitHub Actions used are listed in [the workflows](https://github.com/christopher-talke/azure-devops-backup-utility/tree/main/.github/workflows), each fixed to an exact commit.
