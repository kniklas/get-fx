"use strict";

const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const test = require("node:test");

const {
  extractPackageVersion,
  extractTagVersion,
  isCheckEnabled,
  run,
} = require("./index.js");

function makeTempDir() {
  return fs.mkdtempSync(path.join(os.tmpdir(), "getfx-action-test-"));
}

function writeInitFile(dir, content) {
  const initPath = path.join(dir, "__init__.py");
  fs.writeFileSync(initPath, content, "utf8");
  return initPath;
}

test("extractTagVersion parses refs/tags refs", () => {
  assert.equal(extractTagVersion("refs/tags/v0.1.9"), "v0.1.9");
  assert.equal(extractTagVersion("refs/tags/v0.1.9-dev1"), "v0.1.9-dev1");
  assert.equal(extractTagVersion("refs/heads/master"), "");
  assert.equal(extractTagVersion(""), "");
  assert.equal(extractTagVersion(undefined), "");
});

test("extractPackageVersion parses __version__ cleanly", () => {
  const dir = makeTempDir();
  try {
    const p1 = writeInitFile(
      dir,
      '"""Minimum Python version."""\n__version__ = "0.1.9"\n'
    );
    assert.equal(extractPackageVersion(p1), "v0.1.9");

    const p2 = writeInitFile(dir, "__version__ = '1.2.3-dev2'\n");
    assert.equal(extractPackageVersion(p2), "v1.2.3-dev2");

    const p3 = writeInitFile(dir, "__minPythonVersion__ = '3.8'\n");
    assert.throws(() => extractPackageVersion(p3), /Could not find __version__/);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test("isCheckEnabled defaults to true and rejects invalid values", () => {
  assert.equal(isCheckEnabled(undefined), true);
  assert.equal(isCheckEnabled(""), true);
  assert.equal(isCheckEnabled("true"), true);
  assert.equal(isCheckEnabled("TRUE"), true);
  assert.equal(isCheckEnabled("1"), true);
  assert.equal(isCheckEnabled("false"), false);
  assert.equal(isCheckEnabled("FALSE"), false);
  assert.equal(isCheckEnabled("0"), false);
  assert.equal(isCheckEnabled("no"), false);
  assert.throws(() => isCheckEnabled("maybe"), /Invalid 'enabled'/);
});

test("run passes when tag and package versions match and writes env/outputs", () => {
  const dir = makeTempDir();
  try {
    const initPath = writeInitFile(dir, '__version__ = "0.1.9"\n');
    const envFile = path.join(dir, "github_env");
    const outputFile = path.join(dir, "github_output");
    fs.writeFileSync(envFile, "", "utf8");
    fs.writeFileSync(outputFile, "", "utf8");

    const logs = [];
    const result = run(
      {
        GITHUB_REF: "refs/tags/v0.1.9",
        GITHUB_ENV: envFile,
        GITHUB_OUTPUT: outputFile,
        "INPUT_PACKAGE-INIT-PATH": initPath,
        INPUT_ENABLED: "",
      },
      { log: (m) => logs.push(m), error: (m) => logs.push(m) }
    );

    assert.equal(result.ok, true);
    assert.equal(result.skipped, false);
    assert.equal(result.srcVersion, "v0.1.9");
    assert.equal(result.tagVersion, "v0.1.9");
    assert.equal(fs.readFileSync(envFile, "utf8"), "GETFX_SRC_VER=v0.1.9\n");
    assert.equal(
      fs.readFileSync(outputFile, "utf8"),
      "src-version=v0.1.9\ntag-version=v0.1.9\n"
    );
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test("run fails when tag and package versions differ", () => {
  const dir = makeTempDir();
  try {
    const initPath = writeInitFile(dir, '__version__ = "0.1.9"\n');
    const errors = [];
    const result = run(
      {
        GITHUB_REF: "refs/tags/v0.1.8",
        "INPUT_PACKAGE-INIT-PATH": initPath,
      },
      { log: () => {}, error: (m) => errors.push(m) }
    );

    assert.equal(result.ok, false);
    assert.match(
      errors[0],
      /::error::Different tag and SRC versions v0\.1\.8 vs v0\.1\.9/
    );
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test("run skips failure when enabled is false", () => {
  const dir = makeTempDir();
  try {
    const initPath = writeInitFile(dir, '__version__ = "0.1.9"\n');
    const envFile = path.join(dir, "github_env");
    fs.writeFileSync(envFile, "", "utf8");

    const result = run(
      {
        GITHUB_REF: "refs/tags/v0.1.8",
        GITHUB_ENV: envFile,
        "INPUT_PACKAGE-INIT-PATH": initPath,
        INPUT_ENABLED: "false",
      },
      { log: () => {}, error: () => {} }
    );

    assert.equal(result.ok, true);
    assert.equal(result.skipped, true);
    assert.equal(fs.readFileSync(envFile, "utf8"), "GETFX_SRC_VER=v0.1.9\n");
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test("CLI entrypoint exits non-zero on version mismatch", () => {
  const scriptPath = path.join(__dirname, "index.js");
  assert.throws(
    () =>
      execFileSync(process.execPath, [scriptPath], {
        env: {
          ...process.env,
          GITHUB_REF: "refs/tags/v9.9.9",
        },
        stdio: "pipe",
      }),
    (err) => err.status === 1
  );
});
