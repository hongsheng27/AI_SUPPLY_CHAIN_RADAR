# Data Sources

## Week 1 Sample

The first sample source lives at:

```text
backend/app/data/sources/tsmc_advanced_packaging_2025_excerpt.txt
```

It is a short excerpt from TSMC's official 2025 Annual Report online page:

```text
https://investor.tsmc.com/static/annualReports/2025/english/index.html
```

The metadata fixture lives at:

```text
backend/app/data/sources/tsmc_advanced_packaging_2025_metadata.json
```

The metadata is manually prepared source context, not AI extraction output.

For MVP development, source excerpts must be based on real public material. Avoid storing full copyrighted articles when a short excerpt plus metadata is enough.
