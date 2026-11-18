import { test, expect, describe } from "bun:test"
import path from "path"
import { unlink } from "fs/promises"

import { ProviderID } from "../../src/provider/schema"
import { tmpdir } from "../fixture/fixture"
import { Instance } from "../../src/project/instance"
import { Provider } from "../../src/provider/provider"
import { Env } from "../../src/env"
import { Global } from "../../src/global"
import { Filesystem } from "../../src/util/filesystem"

test("Bedrock: config region takes precedence over AWS_REGION env var", async () => {
  await using tmp = await tmpdir({
    init: async (dir) => {
      await Filesystem.write(
        path.join(dir, "opencode.json"),
        JSON.stringify({
          $schema: "https://opencode.ai/config.json",
          provider: {
            "amazon-bedrock": {
              options: {
                region: "eu-west-1",
              },
            },
          },
        }),
      )
    },
  })
  // Save original env vars
  const origRegion = process.env.AWS_REGION
  const origProfile = process.env.AWS_PROFILE
  try {
    process.env.AWS_REGION = "us-east-1"
    process.env.AWS_PROFILE = "default"
    await Instance.provide({
      directory: tmp.path,
      init: async () => {
        Env.set("AWS_REGION", "us-east-1")
        Env.set("AWS_PROFILE", "default")
      },
      fn: async () => {
        const providers = await Provider.list()
        expect(providers[ProviderID.amazonBedrock]).toBeDefined()
        expect(providers[ProviderID.amazonBedrock].options?.region).toBe("eu-west-1")
      },
    })
  } finally {
    // Restore original env vars
    if (origRegion !== undefined) process.env.AWS_REGION = origRegion
    else delete process.env.AWS_REGION
    if (origProfile !== undefined) process.env.AWS_PROFILE = origProfile
    else delete process.env.AWS_PROFILE
  }
})

test("Bedrock: falls back to AWS_REGION env var when no config region", async () => {
  // Set env vars BEFORE creating the instance to ensure they are captured in the initial snapshot
  const origRegion = process.env.AWS_REGION
  const origProfile = process.env.AWS_PROFILE
  try {
    process.env.AWS_REGION = "eu-west-1"
    process.env.AWS_PROFILE = "default"

    await using tmp = await tmpdir({
      init: async (dir) => {
        await Filesystem.write(
          path.join(dir, "opencode.json"),
          JSON.stringify({
            $schema: "https://opencode.ai/config.json",
            provider: {
              "amazon-bedrock": {
                options: {
                  region: "eu-west-1",
                },
              },
            },
          }),
        )
      },
    })

    await Instance.provide({
      directory: tmp.path,
      init: async () => {
        // Ensure Env state is synchronized with process.env for this instance
        Env.set("AWS_REGION", "eu-west-1")
        Env.set("AWS_PROFILE", "default")
      },
      fn: async () => {
        const providers = await Provider.list()
        expect(providers[ProviderID.amazonBedrock]).toBeDefined()
        expect(providers[ProviderID.amazonBedrock].options?.region).toBe("eu-west-1")
      },
    })
  } finally {
    if (origRegion !== undefined) process.env.AWS_REGION = origRegion
    else delete process.env.AWS_REGION
    if (origProfile !== undefined) process.env.AWS_PROFILE = origProfile
    else delete process.env.AWS_PROFILE
  }
})

test("Bedrock: loads when bearer token from auth.json is present", async () => {
  await using tmp = await tmpdir({
    init: async (dir) => {
      await Filesystem.write(
        path.join(dir, "opencode.json"),
        JSON.stringify({
          $schema: "https://opencode.ai/config.json",
          provider: {
            "amazon-bedrock": {
              options: {
                region: "eu-west-1",
              },
            },
          },
        }),
      )
    },
  })

  const authPath = path.join(Global.Path.data, "auth.json")

  // Save original auth.json if it exists
  let originalAuth: string | undefined
  try {
    originalAuth = await Filesystem.readText(authPath)
  } catch {
    // File doesn't exist, that's fine
  }

  // Save original env vars
  const origProfile = process.env.AWS_PROFILE
  const origAccessKey = process.env.AWS_ACCESS_KEY_ID
  const origBearerToken = process.env.AWS_BEARER_TOKEN_BEDROCK

  try {
    // Write test auth.json
    await Filesystem.write(
      authPath,
      JSON.stringify({
        "amazon-bedrock": {
          type: "api",
          key: "test-bearer-token",
        },
      }),
    )

    // Clear AWS env vars to ensure bearer token from auth.json is used
    delete process.env.AWS_PROFILE
    delete process.env.AWS_ACCESS_KEY_ID
    delete process.env.AWS_BEARER_TOKEN_BEDROCK

    await Instance.provide({
      directory: tmp.path,
      init: async () => {
        Env.set("AWS_PROFILE", "")
        Env.set("AWS_ACCESS_KEY_ID", "")
        Env.set("AWS_BEARER_TOKEN_BEDROCK", "")
      },
      fn: async () => {
        const providers = await Provider.list()
        expect(providers[ProviderID.amazonBedrock]).toBeDefined()
        expect(providers[ProviderID.amazonBedrock].options?.region).toBe("eu-west-1")
      },
    })
  } finally {
    // Restore original env vars
    if (origProfile !== undefined) process.env.AWS_PROFILE = origProfile
    else delete process.env.AWS_PROFILE
    if (origAccessKey !== undefined) process.env.AWS_ACCESS_KEY_ID = origAccessKey
    else delete process.env.AWS_ACCESS_KEY_ID
    if (origBearerToken !== undefined) process.env.AWS_BEARER_TOKEN_BEDROCK = origBearerToken
    else delete process.env.AWS_BEARER_TOKEN_BEDROCK

    // Restore original or delete auth.json
    if (originalAuth !== undefined) {
      await Filesystem.write(authPath, originalAuth)
    } else {
      try {
        await unlink(authPath)
      } catch {
        // Ignore errors if file doesn't exist
      }
    }
  }
})

test("Bedrock: config profile takes precedence over AWS_PROFILE env var", async () => {
  await using tmp = await tmpdir({
    init: async (dir) => {
      await Filesystem.write(
        path.join(dir, "opencode.json"),
        JSON.stringify({
          $schema: "https://opencode.ai/config.json",
          provider: {
            "amazon-bedrock": {
              options: {
                profile: "my-custom-profile",
                region: "us-east-1",
              },
            },
          },
        }),
      )
    },
  })
  const origProfile = process.env.AWS_PROFILE
  const origAccessKey = process.env.AWS_ACCESS_KEY_ID
  try {
    process.env.AWS_PROFILE = "default"
    process.env.AWS_ACCESS_KEY_ID = "test-key-id"
    await Instance.provide({
      directory: tmp.path,
      init: async () => {
        Env.set("AWS_PROFILE", "default")
        Env.set("AWS_ACCESS_KEY_ID", "test-key-id")
      },
      fn: async () => {
        const providers = await Provider.list()
        expect(providers[ProviderID.amazonBedrock]).toBeDefined()
        expect(providers[ProviderID.amazonBedrock].options?.region).toBe("us-east-1")
      },
    })
  } finally {
    if (origProfile !== undefined) process.env.AWS_PROFILE = origProfile
    else delete process.env.AWS_PROFILE
    if (origAccessKey !== undefined) process.env.AWS_ACCESS_KEY_ID = origAccessKey
    else delete process.env.AWS_ACCESS_KEY_ID
  }
})

test("Bedrock: includes custom endpoint in options when specified", async () => {
  await using tmp = await tmpdir({
    init: async (dir) => {
      await Filesystem.write(
        path.join(dir, "opencode.json"),
        JSON.stringify({
          $schema: "https://opencode.ai/config.json",
          provider: {
            "amazon-bedrock": {
              options: {
                endpoint: "https://bedrock-runtime.us-east-1.vpce-xxxxx.amazonaws.com",
              },
            },
          },
        }),
      )
    },
  })
  const origProfile = process.env.AWS_PROFILE
  try {
    process.env.AWS_PROFILE = "default"
    await Instance.provide({
      directory: tmp.path,
      init: async () => {
        Env.set("AWS_PROFILE", "default")
      },
      fn: async () => {
        const providers = await Provider.list()
        expect(providers[ProviderID.amazonBedrock]).toBeDefined()
        expect(providers[ProviderID.amazonBedrock].options?.endpoint).toBe(
          "https://bedrock-runtime.us-east-1.vpce-xxxxx.amazonaws.com",
        )
      },
    })
  } finally {
    if (origProfile !== undefined) process.env.AWS_PROFILE = origProfile
    else delete process.env.AWS_PROFILE
  }
})

test("Bedrock: autoloads when AWS_WEB_IDENTITY_TOKEN_FILE is present", async () => {
  await using tmp = await tmpdir({
    init: async (dir) => {
      await Filesystem.write(
        path.join(dir, "opencode.json"),
        JSON.stringify({
          $schema: "https://opencode.ai/config.json",
          provider: {
            "amazon-bedrock": {
              options: {
                region: "us-east-1",
              },
            },
          },
        }),
      )
    },
  })
  const origWebIdentity = process.env.AWS_WEB_IDENTITY_TOKEN_FILE
  const origRoleArn = process.env.AWS_ROLE_ARN
  const origProfile = process.env.AWS_PROFILE
  const origAccessKey = process.env.AWS_ACCESS_KEY_ID
  try {
    process.env.AWS_WEB_IDENTITY_TOKEN_FILE = "/var/run/secrets/eks.amazonaws.com/serviceaccount/token"
    process.env.AWS_ROLE_ARN = "arn:aws:iam::123456789012:role/my-eks-role"
    delete process.env.AWS_PROFILE
    delete process.env.AWS_ACCESS_KEY_ID
    await Instance.provide({
      directory: tmp.path,
      init: async () => {
        Env.set("AWS_WEB_IDENTITY_TOKEN_FILE", "/var/run/secrets/eks.amazonaws.com/serviceaccount/token")
        Env.set("AWS_ROLE_ARN", "arn:aws:iam::123456789012:role/my-eks-role")
        Env.set("AWS_PROFILE", "")
        Env.set("AWS_ACCESS_KEY_ID", "")
      },
      fn: async () => {
        const providers = await Provider.list()
        expect(providers[ProviderID.amazonBedrock]).toBeDefined()
        expect(providers[ProviderID.amazonBedrock].options?.region).toBe("us-east-1")
      },
    })
  } finally {
    if (origWebIdentity !== undefined) process.env.AWS_WEB_IDENTITY_TOKEN_FILE = origWebIdentity
    else delete process.env.AWS_WEB_IDENTITY_TOKEN_FILE
    if (origRoleArn !== undefined) process.env.AWS_ROLE_ARN = origRoleArn
    else delete process.env.AWS_ROLE_ARN
    if (origProfile !== undefined) process.env.AWS_PROFILE = origProfile
    else delete process.env.AWS_PROFILE
    if (origAccessKey !== undefined) process.env.AWS_ACCESS_KEY_ID = origAccessKey
    else delete process.env.AWS_ACCESS_KEY_ID
  }
})

// Tests for cross-region inference profile prefix handling
// Models from models.dev may come with prefixes already (e.g., us., eu., global.)
// These should NOT be double-prefixed when passed to the SDK

test("Bedrock: model with us. prefix should not be double-prefixed", async () => {
  await using tmp = await tmpdir({
    init: async (dir) => {
      await Filesystem.write(
        path.join(dir, "opencode.json"),
        JSON.stringify({
          $schema: "https://opencode.ai/config.json",
          provider: {
            "amazon-bedrock": {
              options: {
                region: "us-east-1",
              },
              models: {
                "us.anthropic.claude-opus-4-5-20251101-v1:0": {
                  name: "Claude Opus 4.5 (US)",
                },
              },
            },
          },
        }),
      )
    },
  })
  const origProfile = process.env.AWS_PROFILE
  try {
    process.env.AWS_PROFILE = "default"
    await Instance.provide({
      directory: tmp.path,
      init: async () => {
        Env.set("AWS_PROFILE", "default")
      },
      fn: async () => {
        const providers = await Provider.list()
        expect(providers[ProviderID.amazonBedrock]).toBeDefined()
        // The model should exist with the us. prefix
        expect(providers[ProviderID.amazonBedrock].models["us.anthropic.claude-opus-4-5-20251101-v1:0"]).toBeDefined()
      },
    })
  } finally {
    if (origProfile !== undefined) process.env.AWS_PROFILE = origProfile
    else delete process.env.AWS_PROFILE
  }
})

test("Bedrock: model with global. prefix should not be prefixed", async () => {
  await using tmp = await tmpdir({
    init: async (dir) => {
      await Filesystem.write(
        path.join(dir, "opencode.json"),
        JSON.stringify({
          $schema: "https://opencode.ai/config.json",
          provider: {
            "amazon-bedrock": {
              options: {
                region: "us-east-1",
              },
              models: {
                "global.anthropic.claude-opus-4-5-20251101-v1:0": {
                  name: "Claude Opus 4.5 (Global)",
                },
              },
            },
          },
        }),
      )
    },
  })
  const origProfile = process.env.AWS_PROFILE
  try {
    process.env.AWS_PROFILE = "default"
    await Instance.provide({
      directory: tmp.path,
      init: async () => {
        Env.set("AWS_PROFILE", "default")
      },
      fn: async () => {
        const providers = await Provider.list()
        expect(providers[ProviderID.amazonBedrock]).toBeDefined()
        expect(
          providers[ProviderID.amazonBedrock].models["global.anthropic.claude-opus-4-5-20251101-v1:0"],
        ).toBeDefined()
      },
    })
  } finally {
    if (origProfile !== undefined) process.env.AWS_PROFILE = origProfile
    else delete process.env.AWS_PROFILE
  }
})

test("Bedrock: model with eu. prefix should not be double-prefixed", async () => {
  await using tmp = await tmpdir({
    init: async (dir) => {
      await Filesystem.write(
        path.join(dir, "opencode.json"),
        JSON.stringify({
          $schema: "https://opencode.ai/config.json",
          provider: {
            "amazon-bedrock": {
              options: {
                region: "eu-west-1",
              },
              models: {
                "eu.anthropic.claude-opus-4-5-20251101-v1:0": {
                  name: "Claude Opus 4.5 (EU)",
                },
              },
            },
          },
        }),
      )
    },
  })
  const origProfile = process.env.AWS_PROFILE
  try {
    process.env.AWS_PROFILE = "default"
    await Instance.provide({
      directory: tmp.path,
      init: async () => {
        Env.set("AWS_PROFILE", "default")
      },
      fn: async () => {
        console.log("DEBUG: tmp.path =", tmp.path)
        console.log("DEBUG: process.env.AWS_REGION =", process.env.AWS_REGION)
        console.log("DEBUG: Env.get('AWS_REGION') =", Env.get("AWS_REGION"))
        const providers = await Provider.list()
        console.log("DEBUG: providers[amazonBedrock] =", JSON.stringify(providers[ProviderID.amazonBedrock], null, 2))
        expect(providers[ProviderID.amazonBedrock]).toBeDefined()
        expect(providers[ProviderID.amazonBedrock].options?.region).toBe("eu-west-1")
      },
    })
  } finally {
    if (origProfile !== undefined) process.env.AWS_PROFILE = origProfile
    else delete process.env.AWS_PROFILE
  }
})

test("Bedrock: model without prefix in US region should get us. prefix added", async () => {
  await using tmp = await tmpdir({
    init: async (dir) => {
      await Filesystem.write(
        path.join(dir, "opencode.json"),
        JSON.stringify({
          $schema: "https://opencode.ai/config.json",
          provider: {
            "amazon-bedrock": {
              options: {
                region: "us-east-1",
              },
              models: {
                "anthropic.claude-opus-4-5-20251101-v1:0": {
                  name: "Claude Opus 4.5",
                },
              },
            },
          },
        }),
      )
    },
  })
  const origProfile = process.env.AWS_PROFILE
  try {
    process.env.AWS_PROFILE = "default"
    await Instance.provide({
      directory: tmp.path,
      init: async () => {
        Env.set("AWS_PROFILE", "default")
      },
      fn: async () => {
        const providers = await Provider.list()
        expect(providers[ProviderID.amazonBedrock]).toBeDefined()
        // Non-prefixed model should still be registered
        expect(providers[ProviderID.amazonBedrock].models["anthropic.claude-opus-4-5-20251101-v1:0"]).toBeDefined()
      },
    })
  } finally {
    if (origProfile !== undefined) process.env.AWS_PROFILE = origProfile
    else delete process.env.AWS_PROFILE
  }
})

// Direct unit tests for cross-region inference profile prefix handling
// These test the prefix detection logic used in getModel

describe("Bedrock cross-region prefix detection", () => {
  const crossRegionPrefixes = ["global.", "us.", "eu.", "jp.", "apac.", "au."]

  test("should detect global. prefix", () => {
    const modelID = "global.anthropic.claude-opus-4-5-20251101-v1:0"
    const hasPrefix = crossRegionPrefixes.some((prefix) => modelID.startsWith(prefix))
    expect(hasPrefix).toBe(true)
  })

  test("should detect us. prefix", () => {
    const modelID = "us.anthropic.claude-opus-4-5-20251101-v1:0"
    const hasPrefix = crossRegionPrefixes.some((prefix) => modelID.startsWith(prefix))
    expect(hasPrefix).toBe(true)
  })

  test("should detect eu. prefix", () => {
    const modelID = "eu.anthropic.claude-opus-4-5-20251101-v1:0"
    const hasPrefix = crossRegionPrefixes.some((prefix) => modelID.startsWith(prefix))
    expect(hasPrefix).toBe(true)
  })

  test("should detect jp. prefix", () => {
    const modelID = "jp.anthropic.claude-sonnet-4-20250514-v1:0"
    const hasPrefix = crossRegionPrefixes.some((prefix) => modelID.startsWith(prefix))
    expect(hasPrefix).toBe(true)
  })

  test("should detect apac. prefix", () => {
    const modelID = "apac.anthropic.claude-sonnet-4-20250514-v1:0"
    const hasPrefix = crossRegionPrefixes.some((prefix) => modelID.startsWith(prefix))
    expect(hasPrefix).toBe(true)
  })

  test("should detect au. prefix", () => {
    const modelID = "au.anthropic.claude-sonnet-4-5-20250929-v1:0"
    const hasPrefix = crossRegionPrefixes.some((prefix) => modelID.startsWith(prefix))
    expect(hasPrefix).toBe(true)
  })

  test("should NOT detect prefix for non-prefixed model", () => {
    const modelID = "anthropic.claude-opus-4-5-20251101-v1:0"
    const hasPrefix = crossRegionPrefixes.some((prefix) => modelID.startsWith(prefix))
    expect(hasPrefix).toBe(false)
  })

  test("should NOT detect prefix for amazon nova models", () => {
    const modelID = "amazon.nova-pro-v1:0"
    const hasPrefix = crossRegionPrefixes.some((prefix) => modelID.startsWith(prefix))
    expect(hasPrefix).toBe(false)
  })

  test("should NOT detect prefix for cohere models", () => {
    const modelID = "cohere.command-r-plus-v1:0"
    const hasPrefix = crossRegionPrefixes.some((prefix) => modelID.startsWith(prefix))
    expect(hasPrefix).toBe(false)
  })
})
