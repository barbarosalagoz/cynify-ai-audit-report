# art50-scan fixtures

Synthetic homepages, one per directory, served from 127.0.0.1 by `tests/test_art50_scanner.py`.
Each imitates the embed a vendor documents (script host, global, container ids) closely
enough to exercise the scanner's logic. They are **not** copies of real vendor markup,
which changes without notice; the dry run against real sites is what checks the
signatures in `src/art50_scan/data/vendors.json`.

Every external `<script src>` points at a vendor host so detection can see it; the test
harness aborts every request that is not to 127.0.0.1, so nothing leaves the machine.

The red 32x32 square used as an "avatar" is there so a test can prove the saved screenshot
contains no unmasked image pixels.
