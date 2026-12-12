# Normalized Annotation Schema (v1)

This is the only input format the importer accepts in v1. Adapters for public formats such as nuScenes or KITTI are on the roadmap and will be added only after their schemas are checked against official documentation.

> All bundled sample data is **synthetic**: a deterministic generator produces it. It does not come from any real vehicle, employer or client.

## Coordinate convention

| Property | Convention |
|---|---|
| Frame | Sensor/ego frame, right-handed |
| Axes | **x** forward, **y** left, **z** up |
| Units | metres for position and size, radians for yaw |
| Box centre | Geometric centre of the 3D box (not the bottom face) |
| Box size | `length` along the heading (x), `width` (y), `height` (z) |
| Yaw | Rotation about +z, counter-clockwise, normalised to (-π, π] |
| Timestamp | Integer microseconds since Unix epoch (`timestamp_us`) |

## JSON format

```json
{
  "schema_version": "1.0",
  "dataset_name": "synthetic-urban-001",
  "coordinate_units": "m",
  "frames": [
    {
      "frame_index": 0,
      "timestamp_us": 1765584000000000,
      "objects": [
        {
          "object_id": "obj-0001",
          "track_id": "trk-01",
          "class_name": "car",
          "center": [12.4, -3.1, 0.9],
          "size": [4.5, 1.9, 1.6],
          "yaw": 0.05,
          "confidence": null,
          "attributes": {"occlusion": "none", "is_moving": true}
        }
      ]
    }
  ]
}
```

## CSV format (one row per object)

`frame_index,timestamp_us,object_id,track_id,class_name,cx,cy,cz,length,width,height,yaw,confidence,attr_occlusion,attr_is_moving`

The dataset name comes from the upload form. Units are fixed to metres.

## Import-time validation (structural)

The importer **rejects** a record when any of these is true. The rejection and its reason are recorded in the import summary.

- a required field is missing or has the wrong type
- a numeric value is non-finite (NaN or ±Inf)
- `coordinate_units` is not `m`
- `frame_index` is negative, or a `frame_index` appears twice with different timestamps
- an `object_id` is empty

Problems with **meaning** are left to the QA engine and reported there as findings, not import rejections. Examples: unknown class, zero size, duplicate IDs, track inconsistencies. This keeps the import step lossless for review.

## Class taxonomy (v1)

`car, truck, bus, pedestrian, cyclist, motorcyclist, traffic_sign, traffic_light, traffic_cone, barrier`

## Required attributes (SOP v1)

| Class | Required attributes |
|---|---|
| all | `occlusion` ∈ {none, partial, heavy} |
| car, truck, bus, pedestrian, cyclist, motorcyclist | `is_moving` (bool) |
