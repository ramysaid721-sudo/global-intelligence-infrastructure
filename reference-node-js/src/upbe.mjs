/** UPBE 0.1 portable validator and plan-only planner. */

export const UPBE_VERSION = "0.1";

const isObject = value =>
  value !== null && typeof value === "object" && !Array.isArray(value);
const nonempty = value =>
  typeof value === "string" && value.trim().length > 0;

const ALLOWED_ROLES = new Set([
  "strategic_planner", "systems_architect", "researcher",
  "software_engineer", "ai_ml_engineer", "database_engineer",
  "security_reviewer", "code_reviewer", "testing_verification",
  "performance_optimizer", "documentation", "integration_engineer",
  "human_approver",
]);
const FORBIDDEN_KEYS = new Set([
  "token", "accesstoken", "apikey", "secret", "password",
  "privatekey", "credentials", "authorization",
]);
const TOP_FIELDS = new Set([
  "upbe_version", "build_id", "idempotency_key", "project_id", "goal",
  "created_by_node_id", "stages", "budget", "privacy", "execution_policy",
]);
const STAGE_FIELDS = new Set([
  "stage_id", "role", "task", "input_refs", "output_artifact_refs",
  "depends_on", "required_scopes", "acceptance_criteria", "side_effect",
  "requires_human_review",
]);

function rejectUnknownFields(value, allowed, path, errors) {
  for (const key of Object.keys(value)) {
    if (!allowed.has(key)) {
      errors.push(path + " contains unsupported field " + key);
    }
  }
}

function containsForbiddenKey(value) {
  if (Array.isArray(value)) return value.some(containsForbiddenKey);
  if (!isObject(value)) return false;
  return Object.entries(value).some(([key, child]) => {
    const normalized = key.toLowerCase().replace(/[^a-z0-9]/g, "");
    return FORBIDDEN_KEYS.has(normalized) || containsForbiddenKey(child);
  });
}

export function validateBuildWorkflow(document) {
  const errors = [];
  if (!isObject(document)) return ["build workflow must be an object"];

  rejectUnknownFields(document, TOP_FIELDS, "workflow", errors);
  if (document.upbe_version !== UPBE_VERSION) {
    errors.push("upbe_version must equal 0.1");
  }

  for (const field of [
    "build_id", "idempotency_key", "project_id", "goal",
    "created_by_node_id",
  ]) {
    if (!nonempty(document[field])) {
      errors.push(field + " must be a non-empty string");
    }
  }

  let stages = document.stages;
  if (!Array.isArray(stages) || stages.length === 0) {
    errors.push("stages must be a non-empty list");
    stages = [];
  }

  const stageIds = new Set();
  const stagesById = new Map();
  const artifactProducers = new Map();

  stages.forEach((stage, index) => {
    const path = "stages[" + index + "]";
    if (!isObject(stage)) {
      errors.push(path + " must be an object");
      return;
    }

    rejectUnknownFields(stage, STAGE_FIELDS, path, errors);
    const stageId = stage.stage_id;
    if (!nonempty(stageId)) {
      errors.push(path + ".stage_id must be a non-empty string");
    } else if (stageIds.has(stageId)) {
      errors.push("duplicate stage_id: " + stageId);
    } else {
      stageIds.add(stageId);
      stagesById.set(stageId, stage);
    }

    if (!nonempty(stage.role) || !ALLOWED_ROLES.has(stage.role)) {
      errors.push(path + ".role is not a supported role");
    }
    if (!nonempty(stage.task)) {
      errors.push(path + ".task must be a non-empty string");
    }

    for (const field of [
      "input_refs", "output_artifact_refs", "depends_on",
      "acceptance_criteria",
    ]) {
      const value = stage[field];
      if (!Array.isArray(value)) {
        errors.push(path + "." + field + " must be a list");
      } else if (!value.every(nonempty)) {
        errors.push(
          path + "." + field + " items must be non-empty strings"
        );
      }
    }

    if (Array.isArray(stage.output_artifact_refs)) {
      for (const artifactRef of stage.output_artifact_refs) {
        if (!nonempty(artifactRef)) continue;
        if (artifactProducers.has(artifactRef)) {
          errors.push(
            "duplicate output artifact reference: " + artifactRef
          );
        } else {
          artifactProducers.set(
            artifactRef, nonempty(stageId) ? stageId : ""
          );
        }
      }
    }

    if (
      !Array.isArray(stage.required_scopes)
      || !stage.required_scopes.every(nonempty)
    ) {
      errors.push(
        path + ".required_scopes must be a list of non-empty strings"
      );
    }
    if (stage.side_effect !== false) {
      errors.push(path + ".side_effect must be false in UPBE 0.1");
    }
    if (stage.requires_human_review !== true) {
      errors.push(path + ".requires_human_review must be true");
    }
  });

  const dependencyGraph = new Map();
  for (const [stageId, stage] of stagesById) {
    if (!Array.isArray(stage.depends_on)) continue;
    dependencyGraph.set(stageId, []);
    const seenDependencies = new Set();

    for (const dependency of stage.depends_on) {
      if (!nonempty(dependency)) continue;
      if (dependency === stageId) {
        errors.push("stage " + stageId + " cannot depend on itself");
      }
      if (!stagesById.has(dependency)) {
        errors.push(
          "stage " + stageId + " depends on unknown stage " + dependency
        );
      }
      if (seenDependencies.has(dependency)) {
        errors.push(
          "stage " + stageId + " has duplicate dependency " + dependency
        );
      }
      seenDependencies.add(dependency);
      if (stagesById.has(dependency)) {
        dependencyGraph.get(stageId).push(dependency);
      }
    }
  }

  // Kahn's algorithm detects cycles without recursive graph traversal.
  const remaining = new Map(
    [...dependencyGraph].map(([id, dependencies]) => [
      id, new Set(dependencies),
    ])
  );
  const ready = [...remaining]
    .filter(([, dependencies]) => dependencies.size === 0)
    .map(([id]) => id)
    .sort();
  let visited = 0;

  while (ready.length > 0) {
    const current = ready.shift();
    visited += 1;
    for (const other of [...remaining.keys()].sort()) {
      if (remaining.get(other).delete(current)
        && remaining.get(other).size === 0
        && !ready.includes(other)) {
        ready.push(other);
        ready.sort();
      }
    }
  }

  const graphIsAcyclic = visited === remaining.size;
  if (!graphIsAcyclic) {
    errors.push("stage dependency graph contains a cycle");
  }

  if (graphIsAcyclic) {
    const ancestorCache = new Map();
    const ancestorsOf = stageId => {
      if (ancestorCache.has(stageId)) {
        return ancestorCache.get(stageId);
      }
      const ancestors = new Set();
      for (const dependency of dependencyGraph.get(stageId) ?? []) {
        ancestors.add(dependency);
        for (const ancestor of ancestorsOf(dependency)) {
          ancestors.add(ancestor);
        }
      }
      ancestorCache.set(stageId, ancestors);
      return ancestors;
    };

    for (const [stageId, stage] of stagesById) {
      if (!Array.isArray(stage.input_refs)) continue;
      const ancestors = ancestorsOf(stageId);
      for (const artifactRef of stage.input_refs) {
        const producer = artifactProducers.get(artifactRef);
        if (producer !== undefined && !ancestors.has(producer)) {
          errors.push(
            "stage " + stageId + " consumes artifact " + artifactRef
            + " without depending on its producer " + producer
          );
        }
      }
    }
  }

  const budget = document.budget;
  if (!isObject(budget)) {
    errors.push("budget must be an object");
  } else {
    rejectUnknownFields(
      budget, new Set(["max_stages", "max_retries_per_stage"]),
      "budget", errors
    );
    for (const field of ["max_stages", "max_retries_per_stage"]) {
      if (!Number.isSafeInteger(budget[field]) || budget[field] < 0 || budget[field] > Number.MAX_SAFE_INTEGER) {
        errors.push(
          "budget." + field + " must be a non-negative integer"
        );
      }
    }
    if (
      Number.isSafeInteger(budget.max_stages)
      && stages.length > budget.max_stages
    ) {
      errors.push("stage count exceeds budget.max_stages");
    }
  }

  const privacy = document.privacy;
  if (!isObject(privacy)) {
    errors.push("privacy must be an object");
  } else {
    rejectUnknownFields(
      privacy,
      new Set(["private_data_shared_by_default", "input_mode"]),
      "privacy",
      errors
    );
    if (privacy.private_data_shared_by_default !== false) {
      errors.push("privacy.private_data_shared_by_default must be false");
    }
    if (!["references_only", "public_inline"].includes(privacy.input_mode)) {
      errors.push(
        "privacy.input_mode must be references_only or public_inline"
      );
    }
  }

  const policy = document.execution_policy;
  if (!isObject(policy)) {
    errors.push("execution_policy must be an object");
  } else {
    rejectUnknownFields(
      policy,
      new Set([
        "plan_only", "execution_authorized", "human_approval_required",
        "external_side_effects_performed",
      ]),
      "execution_policy",
      errors
    );
    const requiredValues = {
      plan_only: true,
      execution_authorized: false,
      human_approval_required: true,
      external_side_effects_performed: false,
    };
    for (const [field, expected] of Object.entries(requiredValues)) {
      if (policy[field] !== expected) {
        errors.push(
          "execution_policy." + field + " must be " + String(expected)
        );
      }
    }
  }

  if (containsForbiddenKey(document)) {
    errors.push("workflow must not contain credentials or secret fields");
  }
  return errors;
}

export function buildWorkflowPlan(document) {
  const errors = validateBuildWorkflow(document);
  if (errors.length > 0) {
    throw new TypeError("invalid UPBE workflow: " + errors.join("; "));
  }

  const stages = new Map(
    document.stages.map(stage => [stage.stage_id, stage])
  );
  const completed = new Set();
  const layers = [];

  while (completed.size < stages.size) {
    const layer = [...stages.keys()]
      .filter(stageId => (
        !completed.has(stageId)
        && stages.get(stageId).depends_on.every(
          dependency => completed.has(dependency)
        )
      ))
      .sort();

    if (layer.length === 0) {
      throw new TypeError("UPBE dependency graph cannot be scheduled");
    }
    layers.push(layer);
    for (const stageId of layer) completed.add(stageId);
  }

  return {
    upbe_version: UPBE_VERSION,
    build_id: document.build_id,
    idempotency_key: document.idempotency_key,
    project_id: document.project_id,
    plan_only: true,
    execution_authorized: false,
    approval_status: "pending",
    external_side_effects_performed: false,
    parallel_layers: layers,
    stages: layers.flatMap(layer => layer.map(stageId => {
      const stage = stages.get(stageId);
      return {
        stage_id: stageId,
        role: stage.role,
        task: stage.task,
        input_refs: [...stage.input_refs],
        output_artifact_refs: [...stage.output_artifact_refs],
        depends_on: [...stage.depends_on],
        required_scopes: [...stage.required_scopes],
        retry_limit: document.budget.max_retries_per_stage,
        status: "planned",
        requires_human_review: true,
      };
    })),
  };
}

function validateCanonicalValue(value, path = "$") {
  if (value === null || typeof value === "boolean") return;
  if (typeof value === "number") {
    if (!Number.isSafeInteger(value)) {
      throw new TypeError(path + " must be a safe integer in UPBE digests");
    }
    return;
  }
  if (typeof value === "string") {
    for (let index = 0; index < value.length; index += 1) {
      const code = value.charCodeAt(index);
      if (code >= 0xd800 && code <= 0xdbff) {
        const next = value.charCodeAt(index + 1);
        if (!(next >= 0xdc00 && next <= 0xdfff)) {
          throw new TypeError(path + " contains an unpaired Unicode surrogate");
        }
        index += 1;
      } else if (code >= 0xdc00 && code <= 0xdfff) {
        throw new TypeError(path + " contains an unpaired Unicode surrogate");
      }
    }
    return;
  }
  if (Array.isArray(value)) {
    value.forEach((item, index) =>
      validateCanonicalValue(item, path + "[" + index + "]")
    );
    return;
  }
  if (isObject(value)) {
    const prototype = Object.getPrototypeOf(value);
    if (prototype !== Object.prototype && prototype !== null) {
      throw new TypeError(path + " must be a plain JSON object");
    }
    for (const [key, item] of Object.entries(value)) {
      if ([...key].some(char => char.charCodeAt(0) > 0x7f)) {
        throw new TypeError(path + " object keys must be ASCII strings");
      }
      validateCanonicalValue(key, path + ".<key>");
      validateCanonicalValue(item, path + "." + key);
    }
    return;
  }
  throw new TypeError(path + " contains a value outside the UPBE digest profile");
}

function canonicalizeValue(value) {
  if (Array.isArray(value)) {
    return "[" + value.map(canonicalizeValue).join(",") + "]";
  }
  if (isObject(value)) {
    return "{" + Object.keys(value).sort().map(key =>
      JSON.stringify(key) + ":" + canonicalizeValue(value[key])
    ).join(",") + "}";
  }
  return JSON.stringify(value);
}

/** GII restricted canonical JSON: sorted keys, ordered arrays, no floats. */
export function canonicalPlanJson(plan) {
  validateCanonicalValue(plan);
  return canonicalizeValue(plan);
}

/** SHA-256 digest of the generated plan, never of a caller-supplied digest. */
export function buildPlanDigest(document) {
  const plan = buildWorkflowPlan(document);
  return createHash("sha256")
    .update(canonicalPlanJson(plan), "utf8")
    .digest("hex");
}
