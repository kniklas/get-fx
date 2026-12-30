"use strict";

const fs = require("fs");
const path = require("path");

const DEFAULT_PACKAGE_INIT_PATH = "src/getfx/__init__.py";

function getInput(name, env = process.env) {
  const upper = name.toUpperCase();
  const hyphenKey = `INPUT_${upper}`;
  const underscoreKey = `INPUT_${upper.replace(/-/g, "_")}`;
  const raw =
    env[hyphenKey] !== undefined ? env[hyphenKey] : env[underscoreKey];
  return (raw || "").trim();
}

function isCheckEnabled(rawValue) {
  const normalized = (rawValue || "").trim().toLowerCase();
  if (
    normalized === "" ||
    normalized === "true" ||
    normalized === "1" ||
    normalized === "yes" ||
    normalized === "on"
  ) {
    return true;
  }
  if (
    normalized === "false" ||
    normalized === "0" ||
    normalized === "no" ||
    normalized === "off"
  ) {
    return false;
  }
  throw new Error(
    `Invalid 'enabled' input value: '${rawValue}'. Expected true or false.`
  );
}

function extractTagVersion(githubRef) {
  const ref = (githubRef || "").trim();
  if (!ref.startsWith("refs/tags/")) {
    return "";
  }
  return ref.slice("refs/tags/".length);
}

function extractPackageVersion(filePath) {
  const resolved = path.resolve(filePath);
  const content = fs.readFileSync(resolved, "utf8");
  const match = content.match(
    /^[ \t]*__version__\s*=\s*['"]([^'"\r\n]+)['"]/m
  );
  if (!match) {
    throw new Error(`Could not find __version__ in ${filePath}`);
  }
  const rawVersion = match[1].trim();
  return rawVersion.startsWith("v") ? rawVersion : `v${rawVersion}`;
}

function appendGitHubFile(filePath, key, value) {
  if (!filePath) {
    return;
  }
  const safeValue = String(value).replace(/[\r\n]/g, "");
  fs.appendFileSync(filePath, `${key}=${safeValue}\n`, "utf8");
}

function run(env = process.env, log = console) {
  const enabled = isCheckEnabled(getInput("enabled", env));
  const initPath =
    getInput("package-init-path", env) || DEFAULT_PACKAGE_INIT_PATH;

  const srcVersion = extractPackageVersion(initPath);
  const tagVersion = extractTagVersion(env.GITHUB_REF);

  appendGitHubFile(env.GITHUB_ENV, "GETFX_SRC_VER", srcVersion);
  appendGitHubFile(env.GITHUB_OUTPUT, "src-version", srcVersion);
  appendGitHubFile(env.GITHUB_OUTPUT, "tag-version", tagVersion);

  if (!enabled) {
    log.log(
      `Skipping tag/package version verification (enabled=false). ` +
        `src=${srcVersion}, tag=${tagVersion || "<unset>"}`
    );
    return {
      ok: true,
      skipped: true,
      srcVersion,
      tagVersion,
    };
  }

  if (!tagVersion) {
    const message =
      `Could not extract Git tag version from GITHUB_REF ` +
      `('${env.GITHUB_REF || ""}')`;
    log.error(`::error::${message}`);
    return {
      ok: false,
      skipped: false,
      srcVersion,
      tagVersion,
      error: message,
    };
  }

  if (srcVersion !== tagVersion) {
    const message =
      `Different tag and SRC versions ${tagVersion} vs ${srcVersion}`;
    log.error(`::error::${message}`);
    return {
      ok: false,
      skipped: false,
      srcVersion,
      tagVersion,
      error: message,
    };
  }

  log.log(
    `Verified tag version ${tagVersion} matches package version ${srcVersion}.`
  );
  return {
    ok: true,
    skipped: false,
    srcVersion,
    tagVersion,
  };
}

if (require.main === module) {
  try {
    const result = run(process.env, console);
    if (!result.ok) {
      process.exitCode = 1;
    }
  } catch (err) {
    console.error(`::error::${err.message}`);
    process.exitCode = 1;
  }
}

module.exports = {
  DEFAULT_PACKAGE_INIT_PATH,
  appendGitHubFile,
  extractPackageVersion,
  extractTagVersion,
  getInput,
  isCheckEnabled,
  run,
};
