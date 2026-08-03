import type { Artifact, ArtifactType, StageKey } from "@/types/workflow";
import { slugify } from "@/lib/utils";

/**
 * Deterministic pseudo-random based on a string seed so artifacts are stable
 * for the same project across polls.
 */
function seeded(seed: string): () => number {
  let h = 2166136261;
  for (let i = 0; i < seed.length; i++) {
    h ^= seed.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return () => {
    h += 0x6d2b79f5;
    let t = h;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const pick = <T,>(rng: () => number, arr: T[]): T => arr[Math.floor(rng() * arr.length)];

function codeSample(projectName: string, slug: string, rng: () => number): string {
  const module = slug.replace(/-/g, "_");
  const entity = pick(rng, ["Product", "Order", "InventoryItem", "Shipment", "Customer"]);
  const route = pick(rng, ["items", "products", "orders", "inventory", "shipments"]);
  return `from fastapi import FastAPI, Depends, HTTPException, status
from pydantic import BaseModel, Field
from typing import List, Optional
import logging

logger = logging.getLogger("${slug}")
app = FastAPI(title="${projectName}", version="0.1.0")


class ${entity}Create(BaseModel):
    """Payload for creating a new ${entity}."""
    name: str = Field(..., min_length=1, max_length=120, description="Display name")
    sku: str = Field(..., description="Stock keeping unit")
    quantity: int = Field(0, ge=0, description="Available quantity")
    price: float = Field(..., gt=0, description="Unit price")


class ${entity}Response(${entity}Create):
    id: str


class Warehouse(BaseModel):
    id: str
    name: str
    location: str


_inventory: dict[str, dict] = {}
_warehouses: dict[str, Warehouse] = {}


@app.post("/${route}", response_model=${entity}Response, status_code=status.HTTP_201_CREATED)
def create_${entity.toLowerCase()}(payload: ${entity}Create) -> ${entity}Response:
    """Create a new inventory entry."""
    record = ${entity}Response(id=f"inv-{len(_inventory) + 1}", **payload.model_dump())
    _inventory[record.id] = record.model_dump()
    logger.info("created %s id=%s", ${entity}, record.id)
    return record


@app.get("/${route}/{id}", response_model=${entity}Response)
def get_${entity.toLowerCase()}(id: str) -> ${entity}Response:
    """Fetch a single ${entity} by id."""
    record = _inventory.get(id)
    if record is None:
        raise HTTPException(status_code=404, detail="${entity} not found")
    return ${entity}Response(**record)


@app.get("/${route}", response_model=List[${entity}Response])
def list_${entity.toLowerCase()}s(
    warehouse_id: Optional[str] = None,
    in_stock: Optional[bool] = None,
) -> List[${entity}Response]:
    """List ${entity}s, optionally filtered by warehouse or stock status."""
    result = []
    for record in _inventory.values():
        if warehouse_id and record.get("warehouse_id") != warehouse_id:
            continue
        if in_stock is not None and (record["quantity"] > 0) != in_stock:
            continue
        result.append(${entity}Response(**record))
    return result


@app.delete("/${route}/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_${entity.toLowerCase()}(id: str) -> None:
    """Soft-delete an inventory entry."""
    if id not in _inventory:
        raise HTTPException(status_code=404, detail="${entity} not found")
    del _inventory[id]
`;
}

function testSample(slug: string, rng: () => number): string {
  const module = slug.replace(/-/g, "_");
  const fn = pick(rng, ["create_inventory_entry", "list_inventory", "update_stock", "find_low_stock"]);
  return `import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


@pytest.fixture
def auth_headers() -> dict[str, str]:
    return {"Authorization": "Bearer test-token"}


class TestInventoryApi:
    def test_${fn}_returns_201(self, auth_headers) -> None:
        payload = {"name": "Wireless Keyboard", "sku": "KB-001", "quantity": 24, "price": 59.99}
        res = client.post("/inventory", json=payload, headers=auth_headers)
        assert res.status_code == 201
        body = res.json()
        assert body["name"] == "Wireless Keyboard"
        assert body["id"].startswith("inv-")

    def test_${fn}_validates_negative_price(self, auth_headers) -> None:
        res = client.post(
            "/inventory",
            json={"name": "Bad", "sku": "X", "quantity": 0, "price": -5},
            headers=auth_headers,
        )
        assert res.status_code == 422

    def test_get_missing_item_returns_404(self, auth_headers) -> None:
        res = client.get("/inventory/inv-999999", headers=auth_headers)
        assert res.status_code == 404
`;
}

function reviewMarkdown(projectName: string, rng: () => number): string {
  return `# Code Review — ${projectName}

## Summary
The implementation is **well structured** and follows the project conventions.
A few minor issues were raised before approval.

### Blocking
- [x] Input validation on the create endpoint — add \`Field(gt=0)\` for \`price\`.

### Non-blocking
- [ ] Prefer dependency injection for the database session instead of a module-level dict.
- [ ] Add an index on \`sku\` for large inventories.
- [ ] Use \`logging.LoggerAdapter\` to inject request ids.

> Overall score: 8.5 / 10 — ready to proceed to security review.
`;
}

function securityMarkdown(projectName: string): string {
  return `# Security Review — ${projectName}

## Threat model
| Surface | Risk | Mitigation |
| --- | --- | --- |
| Authentication | Medium | Use OAuth 2.0 + short-lived tokens |
| Input validation | Low | Pydantic schemas already enforce bounds |
| Dependency supply chain | Medium | Pin versions, enable Dependabot |
| Secrets management | High | Move API keys to a vault / env |

## Dependency scan
- ✅ \`fastapi\` 0.115.x — no known CVEs
- ✅ \`pydantic\` 2.x — no known CVEs
- ⚠️ \`httpx\` — upgrade to \`>=0.27.2\` to patch a DoS vector

## Recommendations
1. Enforce HTTPS-only cookies.
2. Add rate limiting on the login endpoint.
3. Rotate default secrets before any production deploy.

Verdict: **Proceed** after applying the two flagged patches.
`;
}

function qaMarkdown(projectName: string): string {
  return `# QA Report — ${projectName}

## Execution summary
| Suite | Tests | Passed | Failed | Skipped | Duration |
| --- | ---: | ---: | ---: | ---: | ---: |
| unit | 42 | 42 | 0 | 0 | 1.2s |
| integration | 18 | 17 | 1 | 0 | 4.6s |
| e2e | 9 | 9 | 0 | 0 | 12.3s |

### Failure — \`test_order_total_tax\`
Floating point rounding on the tax line. Fix by using \`Decimal\`.

### Notes
- Coverage at **91.4%**, above the 85% gate.
- No flaky tests detected across three runs.
`;
}

function deployMarkdown(projectName: string): string {
  return `# Deployment Report — ${projectName}

## Environment
- Platform: \`docker-compose\` → staging
- Image: \`registry.local/${projectName}/app:1.0.0\`
- Region: \`us-east-1\`

## Steps completed
- ✅ Build & push image
- ✅ Run migrations (\`alembic upgrade head\`)
- ✅ Health check \`/healthz\` → \`200 OK\`
- ✅ Smoke test passed

## Rollout
- Version \`v1.0.0\` is live at \`https://staging.example.com\`
- Monitoring enabled (metrics, logs, traces)

> Report generated by the Deploy agent.
`;
}

interface Generator {
  type: ArtifactType;
  language?: string;
  render: (projectName: string, slug: string, rng: () => number) => string;
}

const GENERATORS: Record<StageKey, Generator> = {
  requirements: {
    type: "markdown",
    render: (name) => `# Project Requirements — ${name}\n\nA concise brief distilled from the user description.\n\n## Scope\n- Delivery pipeline for a production-grade ${name.toLowerCase()}\n- Human-in-the-loop approval at every design gate\n\n## Non-functional\n- < 200 ms p95 API latency\n- 99.9% uptime target\n- Full audit trail`,
  },
  stories: {
    type: "markdown",
    render: (name, _s, rng) => `# User Stories — ${name}\n\n${storiesMarkdown(rng)}`,
  },
  design: {
    type: "markdown",
    render: (name, _s, rng) => `# Design Documents — ${name}\n\n${designMarkdown(rng)}`,
  },
  code: { type: "code", language: "python", render: codeSample },
  code_review: { type: "markdown", render: (n, _s, rng) => reviewMarkdown(n, rng) },
  security: { type: "markdown", render: (n) => securityMarkdown(n) },
  qa: { type: "markdown", render: (n) => qaMarkdown(n) },
  deploy: { type: "markdown", render: (n) => deployMarkdown(n) },
};

export const ARTIFACT_META: Record<StageKey, { name: string; filename: string }> = {
  requirements: { name: "Project Requirements", filename: "Project_Requirements.md" },
  stories: { name: "User Stories", filename: "User_Stories.md" },
  design: { name: "Design Documents", filename: "Design_Documents.md" },
  code: { name: "Generated Code", filename: "Generated_Code.py" },
  code_review: { name: "Code Review", filename: "Code_Review.md" },
  security: { name: "Security Review", filename: "Security_Review.md" },
  qa: { name: "Test Cases & QA", filename: "QA_Report.md" },
  deploy: { name: "Deployment Report", filename: "Deployment_Report.md" },
};

export function buildArtifact(stage: StageKey, projectName: string, seed: string, version = 1): Artifact {
  const gen = GENERATORS[stage];
  const rng = seeded(`${seed}:${stage}:${version}`);
  const slug = slugify(projectName);
  const content = gen.render(projectName, slug, rng);
  const meta = ARTIFACT_META[stage];
  const now = Date.now();
  return {
    id: stage,
    key: stage,
    stage,
    name: meta.name,
    filename: meta.filename,
    type: gen.type,
    language: gen.language,
    content,
    bytes: new Blob([content]).size,
    version,
    status: "complete",
    createdAt: now - 1000,
    updatedAt: now,
  };
}

function storiesMarkdown(rng: () => number): string {
  const titles = [
    ["As an admin, I can add new inventory items", "Critical", "Acceptance: an item persists with unique SKU and is visible in the listing."],
    ["As a user, I can search inventory by name or SKU", "High", "Acceptance: search returns matches within 200 ms, case-insensitive."],
    ["As a user, I can adjust stock levels with a reason", "High", "Acceptance: every change writes an audit entry with reason and actor."],
    ["As a manager, I can export inventory as CSV", "Medium", "Acceptance: export reflects the current filter and includes headers."],
    ["As an operator, I receive low-stock alerts", "Medium", "Acceptance: alert triggers when quantity drops below the configured threshold."],
  ];
  return titles
    .map(
      ([t, p, a], i) => `## US-${i + 1} · ${t}  \n**Priority:** ${p}  \n**Acceptance criteria:** ${a}`,
    )
    .join("\n\n");
}

function designMarkdown(rng: () => number): string {
  const db = pick(rng, ["PostgreSQL", "SQLite + async", "DynamoDB"]);
  const queue = pick(rng, ["Redis Streams", "SQS", "Kafka"]);
  return `## Functional design
- REST API over \`/api/v1\` with JSON payloads.
- Auth via JWT, scoped roles: \`admin\`, \`operator\`, \`viewer\`.

## Technical design
- Stack: FastAPI + Pydantic v2, data stored in **${db}**.
- Async workers consume from **${queue}** for export jobs.
- Observability: OpenTelemetry traces, structured JSON logs.

### Data model
- \`inventory_item\` (id, sku, name, quantity, price, warehouse_id, updated_at)
- \`stock_movement\` (id, item_id, delta, reason, actor, created_at)
- \`warehouse\` (id, name, location)

### API surface
\`\`\`text
POST   /api/v1/inventory        # create
GET    /api/v1/inventory        # list + filters
GET    /api/v1/inventory/{id}   # read
PATCH  /api/v1/inventory/{id}   # partial update
POST   /api/v1/inventory/export # async CSV export
\`\`\`
`;
}

export function requirementsSummary(projectName: string, requirements: string[]): string {
  const head = requirements.slice(0, 3);
  const more = requirements.length - head.length;
  return [
    `**${projectName}** — parsed **${requirements.length}** requirements from your description.`,
    ...head.map((r) => `- ${r}`),
    more > 0 ? `- …and ${more} more` : "",
  ]
    .filter(Boolean)
    .join("\n");
}

export function requirementsMarkdown(projectName: string, requirements: string[]): string {
  const bullets = requirements.map((r, i) => `1. **${r}**`).join("\n");
  return `# Requirements — ${projectName}\n\n${bullets}\n\n## Acceptance criteria\n\n- Each requirement is traceable to at least one user story.\n- Requirements marked \`P0\` block the release.\n`;
}
