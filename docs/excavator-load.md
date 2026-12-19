<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Static excavator loads through the arm cycle

[Compare payloads and equipment offline](build-plan.html#excavator-load) · [Arm geometry](excavator-cycle.md) · [Handoff replay](earthwork-mission.md) · [OCE-EXC-01 design inputs](../hardware/exc01/README.md)

**AI-assisted hobby study, owner review pending.** This screen exercises part of EXC-D02 on the synthetic arm and level-ground track layout. It uses the established geometry from the BUNKER-01 utility enclosure. The masses, pin geometry, pressure and support inputs are fictional comparison values. The model has no equipment rating, field release or measured ground data.

## Which constraint governs

The first 0.280 m³ bucket pass weighs 392 kg under the damp-loam assumption and 585.2 kg under the wet-gravel assumption. The loader fills each modeled bucket to capacity when there is enough material left on that hauler's ticket. Partial passes keep their exact volumes. The [earthworks reference cases](earthworks.md) document the density source and bucket-volume proxy. The load screen derives its payloads from the complete schedule, before any receipt or energy cutoffs.

| Levelled skip, three haulers | Damp loam | Wet gravel |
|---|---:|---:|
| Material in a full bucket pass | 392 kg | 585.2 kg |
| Peak sampled track pressure | 74.42 kPa | 81.07 kPa |
| Minimum sampled contact pressure | 3.25 kPa | −2.55 kPa |
| Peak sampled boom extension pressure | 24.30 MPa | 26.66 MPa |
| Connected mission and concrete | 211 destination receipts, 17.6625 m³ placed | Zero loads admitted, zero concrete placed |

The peak ground sample for the loam case occurs about 20.3% of the way through the dig-to-lift joint path. The mean at that sample is only 38.84 kPa. The boom pressure governs on a different leg, as the arm approaches the receiver. The gravel case is held before dispatch. Its negative pressure indicates that the full-contact assumption fails. The reported 81.07 kPa is an extrapolation of that same pressure field. Actual pressure after partial contact is unknown.

The offline comparison also offers a lower synthetic boom pressure allowance and a track footprint that overlaps the cut. These exercise cylinder and support holds independently. Changing from a levelled to a heaped skip changes the number of trips and bucket passes. If the selected skip still fits a full 0.280 m³ bucket, the peak bucket mass and the load screen stay the same at a given density.

## Run the combined study

```sh
oce build-plan --earthworks --haulers 3 --loose-density-kg-m3 2090 \
  --arm-cycle examples/earthworks/synthetic-arm-cycle.json \
  --arm-load-case examples/earthworks/synthetic-arm-load.json \
  --mission-case examples/earthworks/synthetic-native-mission.json \
  --concrete-flow examples/concrete/synthetic-bunker.json \
  --output-dir builds/excavator-load/gravel
```

From a source checkout, use `PYTHONPATH=src python3 -m open_construction_equipment` in place of `oce`. The results are in `details.excavatorLoad`. The model requires both `--arm-cycle` and `--earthworks`. It is optional and also holds BW-008 and concrete without a mission file.

The load case binds to the geometry by revision and `cycleDigest`. The digest is SHA-256 over the canonical sorted JSON of the arm case and modeled cut bounds. If the geometry changes, inspect the new `details.excavatorCycle.cycleDigest` and review whether the mass and cylinder assumptions still correspond to it. A geometry failure, mismatched digest or footprint overlap blocks the study before the first load evaluation. The pass schedule and its computed density are taken from the current run. There is no stored receipt that can be reused across different spoil assumptions.

| Input group | What it describes |
|---|---|
| `tracks` | Contact center relative to the slew axis, contact length, shoe width, track center spacing and a synthetic pressure allowance. The tracks are level, parallel and fixed in plan |
| `mass` | Lower body weight and CG fixed relative to the track frame. Slewing house mass and signed radial CG. Boom, stick and bucket masses and axial CG fractions. A separate bucket-axis fraction for contents |
| `cylinders` | One direct pin cylinder per relative pitch joint. Parent and child pin positions are expressed in their own link frames about the joint. The input also states allowable cylinder length, bore, rod diameter and ideal pressure allowance |

All three length and mass arrays use boom, stick and bucket order. Pressures in the input and report are in MPa for cylinders and kPa for the two track footprints. All positions are anonymous relative metres. Neither the example cylinder dimensions nor its pressure comparator describes a particular machine.

## What is calculated

**Loads.** The check uses vertical gravity on the undercarriage, slewing house, links, bucket and material. For each of the three legs from the filled bucket at the low corner through the release pose, it checks both zero contents and the maximum mass per pass. At any fixed pose, signed cylinder force and the underlying track pressure at a point are affine in the content mass. These two endpoints bound every intervening mass under the assumed material CG. The three return legs use the empty bucket. The fill and release arrows in the geometric scene are bookkeeping boundaries. Soil resistance during bucket filling, moving material in the bucket, machine acceleration, slope, shock, winds and cycle timing require additional models.

**Cylinders.** The gravity moment about each pin is the sum of downstream weight times its signed horizontal distance in the arm plane. A direct cylinder's signed leverage is the change in pin-to-pin distance per radian of relative joint motion. Dividing joint moment by signed leverage gives a push or pull force. The pressure screen uses the piston area on extension and the annular area on retraction, with zero opposing chamber pressure. Stroke and leverage are checked independently. The test leaves rod buckling, pin loads, structural strength, friction, pump flow, heat, load holding and protection coordination open.

**Tracks.** The centered, rigid foot model places a plane of pressure over two separated rectangular track areas. For total weight (W) and vertical-load first moments (X,Y) about the track footprint center, the field is `p = W/A + Xx/Jx + Yy/Jy`, where `Jx` and `Jy` are the integrals of `x²` and `y²` over both tracks. This makes the integrated force and moments balance exactly. Each outer pressure extremum and both track reactions are computed. The screen holds when the pressure fit would require tension or exceed the supplied allowance. A separate check tracks the first-moment margin to each tipping axis at the support hull. The model leaves the footprint pressures uncorrected if one track would lose contact. Soil strength, settlement, slope, water and edge surcharge are separate findings for the real site.

**Whole path.** The screen bounds the change in gravity moments, track pressure, pin spacing and cylinder leverage over each joint-space interval, using the angular change of each link. A sample that exceeds a limit gives a witness. Otherwise the algorithm either proves a positive margin over the interval under the model or subdivides it. Unknown margins at the subdivision limit also hold the work. Signed pin leverage must stay away from zero. For a clear case, `minBoundMargins` gives conservative margins in kPa for contact and bearing, kN·m for tipping, metres for stroke and leverage, and MPa for cylinder pressure. The browser shows the most adverse **sampled** measures. Held cases may stop a leg before its peak is found.

The public abstract of ISO 10567 covers hydraulic lift and machine-tipping limits. Volvo's example chart reports separate ratings by arm configuration, reach, elevation and direction. The arm-end ratings exclude the bucket. The ground conditions guide illustrates pressure concentrations and partial track contact. These references were consulted on 2026-12-18. They explain needed inputs and supply no rating for this synthetic assembly. [ISO 10567:2007](https://www.iso.org/standard/32386.html) · [Volvo EC230 Electric guide, pp. 8–9](https://www.volvoce.com/-/media/volvoce/global/products/electric-machines/electric-excavators/brochures/ec230-electric/product_guide_ec230_electric_stagev_en_21_20061489_b.pdf#page=9) · [Ground Conditions for Construction Plant, pp. 29–30](https://cpa.uk.net/wp-content/uploads/2025/04/SFPSG-Guidance-on-Ground-Conditions-Published-Document-with-logos-1.pdf#page=30)

[Model source](../src/open_construction_equipment/excavator_load.py) · [Regression tests](../tests/test_excavator_load.py) · [BUNKER-01 quality gates](../projects/bunker01/construction/quality-gates.csv)
