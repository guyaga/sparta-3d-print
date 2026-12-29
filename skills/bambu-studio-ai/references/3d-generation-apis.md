# AI 3D Generation API Reference

## Meshy (docs.meshy.ai)
- API v2 only (v1 and Text to 3D preview/refine stop on 15 March 2027). Base `https://api.meshy.ai/openapi/v2`
- Text-to-3D: `POST /text-to-3d` (one call, `should_texture: false` for a print mesh)
- Image-to-3D: `POST /image-to-3d`; 2-4 photos: `POST /multi-image-to-3d`
- Read every task: `GET /tasks/{id}` → `status`, `output.model_urls`
- Print: `POST /print/analyze` (free), `/print/repair` (10), `/print/multi-color` (10), `/print/split` (10)
- Models: `meshy-7.5` (= `latest`) for prints, `meshy-7` texture for colour prints, `meshy-6-lite` drafts
- Auth: `Bearer {api_key}` (`MESHY_API_KEY`), or the official CLI (`npm i -g meshy-cli@1`, `meshy auth login`)
- Full print flow: the `meshy-3d-print` skill in this pack
- Formats: STL, 3MF, OBJ, FBX, GLB, USDZ, BLEND
- Pricing: Free tier → $20/mo Pro

## Tripo3D (platform.tripo3d.ai)
- Text-to-3D: `POST /v2/openapi/task` type=text_to_model
- Image-to-3D: `POST /v2/openapi/task` type=image_to_model
- Auth: `Bearer {api_key}`
- Python SDK: `pip install tripo3d`
- Pricing: Free tier → $10/mo

## Printpal (printpal.io/api/documentation)
- Generate: `POST /api/generate`
- Status: `GET /api/generate/{uid}/status`
- Download: `GET /api/generate/{uid}/download`
- Auth: `X-API-Key: {key}`
- Optimized for 3D printing (printable geometry)

## 3D AI Studio (docs.3daistudio.com/API)
- Generate: `POST /v1/generate`
- Auth: `Bearer {api_key}`
- Early access (request API key)

## Hyper3D Rodin (developer.hyper3d.ai)
- Text/Image-to-3D: `POST /api/v2/rodin` (multipart/form-data)
- Status: `POST /api/v2/status` (subscription_key JWT polling)
- Download: `POST /api/v2/download` (task_uuid → signed URLs)
- Auth: `Bearer {api_key}`
- Tiers: Regular, Gen-2 (set via `BAMBU_RODIN_TIER` or config `rodin_tier`)
- Formats: GLB (PBR), Quad mesh mode
- Note: Task ID is composite `uuid::subscription_key` to support status polling
- Pricing: Business subscription required
