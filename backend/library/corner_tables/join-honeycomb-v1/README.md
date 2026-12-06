# Honeycomb Join construction seeds

Algorithm 6 uses these immutable construction seeds from the canonical 1HB
library. Each supported angle (60, 75, 90, 105, 120 degrees) has 882 cases.
The manifest binds source shard hashes and the source manifest hash. Rows retain
canonical receipt hashes, bp-pair conditions, retained offsets, insertion counts
and fixed endpoint anchor coordinates. No fitted molecular coordinates are
transferred into the joined structure; native fitting and whole-join validation
remain mandatory.

Reproduce with `scripts/package_join_angle_offsets.py SOURCE DESTINATION --family hc`
using the manifest-bound canonical source. This package is distinct from the
square algorithm-5 package, so existing feature histories keep their table hash.
