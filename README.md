Org profile for [Rubik MD](https://github.com/RubikMD). The public page is `.github/profile/README.md`.

## Pull request status in Slack

The Slack workflow posts when a pull request opens. It edits the same message
when the pull request changes state.

Run the offline workflow tests from the repository root.

```sh
python3 -B -m unittest discover -s tests
```

The infrastructure runbook covers setup and the live message check.
[Slack PR status runbook](https://github.com/RubikMD/rubikmd-infra/blob/main/docs/runbooks/slack-pr-links.md).
