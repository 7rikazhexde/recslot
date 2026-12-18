// semantic-release config, adapted from 7rikazhexde/json2vars-setter.
//
// semantic-release-gitmoji reads the gitmoji at the start of each commit since
// the last tag: :boom: gives a major release, :sparkles: a minor one, and the
// fixes listed under patch a patch release. Other gitmoji (:memo:, :lipstick:,
// ...) do not make a release on their own, but they are listed in the notes.
//
// The release notes come from .github/release-notes-template.hbs, which has a
// section for each gitmoji this repository uses; every item repeats its gitmoji.
// Commits that start with an emoji outside gitmoji (such as 🎥) are grouped by
// the emoji's name too, so the template can give them a section.
// CommonJS, so the template can be read from that file at load time.

const fs = require("fs");
const path = require("path");

const releaseNotesTemplate = fs.readFileSync(
  path.join(__dirname, ".github", "release-notes-template.hbs"),
  "utf8",
);

module.exports = {
  branches: ["main"],
  tagFormat: "v${version}",
  plugins: [
    [
      "semantic-release-gitmoji",
      {
        releaseRules: {
          major: [":boom:"],
          minor: [":sparkles:"],
          patch: [
            ":bug:",
            ":ambulance:",
            ":lock:",
            ":zap:",
            ":rocket:",
            ":wrench:",
            ":recycle:",
            ":fire:",
            ":arrow_up:",
            ":arrow_down:",
            ":pushpin:",
            ":pencil2:",
            ":globe_with_meridians:",
            ":alien:",
          ],
        },
        releaseNotes: {
          template: releaseNotesTemplate,
          // One line per commit: its short hash as a link, then the subject.
          // The default partial also links "#13" style references in the body
          // as GitHub issues, but those numbers are files in .issues/, so it is
          // replaced. The triple braces keep quotes as they are.
          partials: {
            commitTemplate:
              "[`{{commit.short}}`](https://github.com/{{owner}}/{{repo}}/commit/{{commit.long}}) {{{trim subject}}}",
          },
          helpers: {
            trim: (text) => String(text ?? "").trim(),
            // The commits of one gitmoji, looked up by the emoji itself. The
            // template names most sections ("bug"), but the plugin's node-emoji
            // has no name for a plain 👷, so that section uses this. The commits
            // map is a Proxy that only answers names, so read past it.
            gitmoji: function (emoji) {
              return Object.getOwnPropertyDescriptor(this, emoji)?.value;
            },
          },
        },
      },
    ],
    [
      "@semantic-release/exec",
      {
        // The version lives in pyproject.toml and in recslot/__init__.py.
        prepareCmd:
          "uv version --no-sync ${nextRelease.version} && " +
          "sed -i -E 's/^__version__ = \".*\"/__version__ = \"${nextRelease.version}\"/' src/recslot/__init__.py && " +
          "uv lock",
      },
    ],
    [
      "@semantic-release/changelog",
      {
        changelogFile: "CHANGELOG.md",
      },
    ],
    [
      "@semantic-release/git",
      {
        assets: ["pyproject.toml", "uv.lock", "src/recslot/__init__.py", "CHANGELOG.md"],
        message:
          ":bookmark: chore(release): v${nextRelease.version} [skip ci]\n\n${nextRelease.notes}",
      },
    ],
    [
      "@semantic-release/github",
      {
        // The install command in the README uses releases/latest/download/install.ps1,
        // so it always runs the script of the newest tag, never that of main. The
        // release is published only after its assets are uploaded.
        assets: [{ path: "scripts/install.ps1" }],
      },
    ],
  ],
};
