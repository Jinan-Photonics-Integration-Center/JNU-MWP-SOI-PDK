<p align="right">
  <a href="CHANGELOG.md"><img src="docs/assets/readme/lang-zh.svg" alt="简体中文" height="30"></a>
  <a href="CHANGELOG.en.md"><img src="docs/assets/readme/lang-en-active.svg" alt="English (current)" height="30"></a>
</p>

# Changelog

[Back to README](README.en.md) · [Full commit history](https://github.com/Jinan-Photonics-Integration-Center/JNU-MWP-SOI-PDK/commits/JNU_MWP_PDK_V1.18/)

Updates are listed newest first. Historical dates follow Git commit dates in Beijing time (UTC+8). Related changes on the same day are grouped; the full commit history shows the content and timestamp of every commit.

## 2026-12-27 · V1.18 development

- All three 1550 nm optical switch blackboxes now show the deep trenches (201/0) from their whiteboxes. Whitebox replacement still recognizes older static copies without trenches.
- V1.17 was merged into `main` through [PR #20](https://github.com/Jinan-Photonics-Integration-Center/JNU-MWP-SOI-PDK/pull/20). The development branch and KLayout menu now use V1.18. The handbook remains at V1.17.

## 2026-12-27 · V1.17

- Both READMEs now identify the Chinese handbook released on December 24 as V1.17.

## 2026-12-26 · V1.17

- Updated the blackbox footprint and output port position of the 1550 nm 50:50 TE-input polarization rotator.

## 2026-12-23 · V1.17 development

- Added local MCP tools for GDS inspection, editing versioned copies and comparing two groups of waveguides. Operations include grating pitch, multi-channel routing, composite guides, arrays, GDS assembly, metal pads, pins and layer filtering. Blackbox replacement requires authorized whiteboxes and explicit opt-in.

## 2026-12-16 · V1.17 development

- Renamed 202/0 to `Stitching Recognition` in the Layers panel and Layer Exclude. Existing selections are preserved.
- Added `Edge_coupler_maker` and `Dicing_maker` as public fixed markers in Pcell components. Both use Si 1/0 with labels on Text 10/0, have no optical ports and can be placed in KLayout or via MCP. The `Dicing_maker` label identifies the long edge as the dicing direction.

## 2026-12-14 · V1.17 development

- The local MCP server can now preview GDS by cell, layer and region, sum waveguide lengths by width, and run native KLayout DRC with marker locations and a full report.

- Merged V1.16 into `main` via [PR #19](https://github.com/Jinan-Photonics-Integration-Center/JNU-MWP-SOI-PDK/pull/19). The development branch and PDK menu now use V1.17.

## 2026-12-14 · V1.16 device libraries and local MCP

- Added a [local MCP server](docs/SOI_MCP.md) for device discovery, port and parameter lookup, and versioned GDS generation. The Python layout API and JSON command-line entry point have been removed. Existing scripts need migration.

- Whiteboxes and blackboxes now have separate 1550nm and 1310nm groups. Each dropdown entry shows JNULib followed by its band and type. The ten parametric devices appear under JNULib with the description Pcell components. Their registered library name is `JNULib_Pcell`.
- New placements use short names. Source GDS files and blackbox labels are preserved. Replacement checks library identity and band, with geometry matching for static copies.
- Added a bilingual startup notice with a per-release opt-out. Back up older layouts before migrating Defunct references and verify connections afterward.

## 2026-12-09

- Merged V1.15 into `main` via PR #18 and advanced the development branch and PDK menu to V1.16.

- Flattened the 50/50 TE-input PR and removed its taper parameter text. Each whitebox end has a 5 µm straight extension. The blackbox shows a 0.2 µm straight extending inward from each corresponding facet. Both libraries now list the TM0-to-TE0 PR only as `1550_PR_TM0-to-TE0`.

- The 50/50 PR now carries a reciprocity and shallow-etch note in both libraries, plus an author and date in the whitebox.

- Updated the geometry and ports of `1550_PR_TM0_TE0`. Both libraries label opt1 (left) TM0 and opt2 (right) TE0. Both ports are now 500 nm wide. Check connections in existing layouts. Removed the obsolete `1550_PR` library entry.

- Added `1550_PR_50/50_TE0-to-TM0_TE-input` and renamed `1550_PR_TM0_TE0` to `1550_PR_TM0-to-TE0`. Both previous device names still resolve in existing layouts.

- Renamed the fixed device `1550_PR` to `1550_PR_TM0_TE0` in the whitebox, blackbox and scripting catalog. Existing layout references remain supported.

- Blackbox replacement now recognizes static 95/5 splitters when GDS export changes PinRec or Text label size and alignment. Port coordinates, ratio labels, and geometry must still match.

## 2026-12-08

- Merged V1.14 into `main` via PR #16 and advanced the development branch and PDK menu to V1.15.
- V1.13 installations on `main` can upgrade from **Check for PDK Updates**. Restarting migrates the old package link and preserves installed whiteboxes.
- Added **Layout → Replace Blackboxes with Whiteboxes** for linked devices and matching static GDS cells. Replacement requires the corresponding installed whiteboxes, preserves instance placement and arrays, and can be undone in one step.

## 2026-12-07 · Optical switch with 500 nm arms

- V1.13 was merged into `main` in PR #15. The development branch and menu version advance to V1.14.
- `1550_500nm-width_optical_switch_v1` — Added the switch and its blackbox. Each 210 µm center section contains a 170 µm straight waveguide with a width of 2 µm. A 20 µm linear taper at each end connects to a 500 nm S-bend. The heater straights and both deep trenches are each 100 µm longer.

## 2026-12-04 · Thermal phase shifter and optical switch blackboxes

- V1.12 was merged into `main` in PR #14. The development branch and menu version advance to V1.13.
- The 998/0 blackbox body covers the source 201/0 deep trench and encloses the M1/M2 metal on optical switches.

- Add a thermal phase shifter PCell with a 100 × 3 µm heater, two 15 × 10 µm M2 contact paths and a 0.5 µm waveguide by default. Both optical switch blackboxes now include their source M1 heaters and M2 paths.

## 2026-12-02 · M1 heater spacing

- The minimum edge-to-edge spacing on M1 (11/0) increases from 6 µm to 8 µm with the existing 2 nm DRC tolerance.

## 2026-12-01 · Installer update check

- The public PDK installer keeps local commits when main already includes the remote revision. If the histories diverge, users can back up local commits to a local branch and return the installation to the official main branch for future updates.

## 2026-11-30 · V1.12 development branch

- V1.11 was merged into `main` in PR #12. The development branch and menu version advance to V1.12.

## 2026-11-23 · V1.11 development branch

- V1.10 was merged into `main` in PR #10. The development branch and menu version advance to V1.11.

## 2026-11-23 · 1550 nm 1×8 and 1×10 MMIs

- Add `1550_1x8_MMI` and `1550_1x10_MMI` with 500 nm optical ports to the independent whitebox library and the PDK blackbox library.

## 2026-11-18 · Layer Exclude

- Layer Exclude now lists Keep out (202/0). It is selected by default and remembers the last confirmed choice.
- Correct the Deep Trench selection from 40/0 to 201/0 to match the technology and DRC layers.

## 2026-11-17 · 1310 nm terminator name

- Rename `1310_500nm_TE_terminator` to `1310_350nm_TE_temminator` in the whitebox filename, top cell and blackbox. Preserve geometry, text and the 350 nm port, with read compatibility for old whitebox names.

## 2026-11-16 · Cell coverage blocks

- Add Layout → Generate Cell Blocks: create 202/0 rectangles around the current structure, selected instance definitions, or direct child structures, with an optional margin and undo support.
- Bounds follow recursive process geometry while excluding pins, recognition layers and old blocks. Regeneration updates only tool-owned rectangles, preserves user geometry, and skips library cells and PCells.

## 2026-11-12 · Standalone bend lengths

- Fix duplicate or empty draft preset names blocking Manage/Delete or closing the dialog. These actions restore the saved name while retaining preset parameters and notes; confirming generation still validates the name.
- Position the Path to Waveguide capacity warning at the center-right of the current screen to keep central waveguides visible.
- Waveguide length and grouped length difference support `Pcell_Bend_90deg` (Circular, Bezier and Euler), mixed with supported waveguides and ordinary Spirals. Reports include width and bend parameters, count each standalone 90° bend once, and account for arrays and instance scaling.

## 2026-11-11 · Local whitebox source directory

- Support a whitebox GDS source directory through `jnu_whitebox_source.json` in the KLayout user directory. Restarting or reloading JNU PDK reads saved source edits; invalid configuration produces a message and falls back to the installed copy.

## 2026-11-10 · Path to Waveguide

- DevRec (68/0) is hidden by default in the SOI layer settings and can be enabled manually in the layer list.
- The warning automatically highlights segments that cannot fit the requested bend radius or fixed transitions. Uncheck the option or close the warning, including by continuing to generate the waveguide, to clear the highlights.

## 2026-11-09 · V1.10 development branch

- Add a JNU SOI layout API and JSON batch entry point for device discovery, PCell placement, named-port routing, and GDS export.

- V1.9 was merged into main in PR #7. The development branch and menu version advance to V1.10.
- The native DRC now requires 8 µm of minimum M2 edge-to-edge spacing, up from 6 µm. M1 spacing and deep-trench-to-M2 spacing are unchanged.

## 2026-11-09 · Blackbox optical port annotations and 1550 PR

- Added `1550_PR`, a 1550 nm polarization rotator with two optical ports. The authorized device library provides the whitebox, and the PDK includes the blackbox.

- Blackboxes for SOI polarization devices and splitters retain the source Text (10/0) annotations for inputs, outputs, polarization and splitting ratios next to the corresponding PinRec names, inside the blackbox outline. PinRec names and port geometry are unchanged.

## 2026-11-07 · Whitebox update prompts and blackbox synchronization

- At startup, KLayout checks for whitebox updates only when the library is installed and accessible. The prompt opens the existing updater; missing access or connectivity is ignored.
- The local whitebox publishing command generates and verifies blackboxes, then publishes only changed blackbox GDS files to the existing PDK development branch.
- Both `JNULib` and `JNULib_BlackBox` display the SOI PDK version while retaining their registered names.
- `Pcell_Taper` uses the last confirmed parameters for new placements and retains them across restarts. Canceling or opening an older GDS does not change them.

## 2026-11-01 · Paperclip code maintenance

- Share axis-aligned segment classification between paperclip variants and reuse bend-type normalization.
- Remove duplicate waveguide layer initialization and share parameter-state writes for bend and S-bend PCells.

## 2026-10-31 · DRC deep trench layer

- Use layer 201/0 for deep trench spacing checks against metal.

## 2026-10-30 · Whitebox library organization transfer

- Move the private whitebox repository into the organization, update the installer URL and retain compatibility with existing checkouts.

## 2026-10-30 · Installer update protection

- Allow updates with non-conflicting untracked files while preserving local data; stop on modified tracked files or conflicting untracked files. Accept the public repository URLs before and after the organization transfer.

## 2026-10-30 · V1.8 development branch

- Merge V1.7 into main and rename the development branch to V1.8, updating the menu version.

## 2026-10-30 · V1.9 development branch

- Merge V1.8 into main and rename the development branch to V1.9, updating the menu version.

## 2026-10-30 · License copyright notice

- Update the JNU copyright contributors in the MIT license.

## 2026-10-30 · Array instance snapping

- Snap components supports array instances as moving or reference objects and snaps the nearest opposing ports while preserving the array.

## 2026-10-28 · Edge coupler port markers

- Remove PinRec and port labels from the four fork tips of all three edge couplers; retain the circuit connection port and update the blackboxes.

## 2026-10-28 · Edge coupler port extensions

- Extend the four fork tips of each edge coupler with 40 µm straight waveguides matching the tip widths, move the ports to the new ends and update the blackboxes.

## 2026-10-26 · Waveguide output layer selection

- Add a Waveguide Layer dropdown to Path to Waveguide, defaulting to Si (1/0), with technology layers and custom layers from the current layout. Single-width, composite-width and user-defined modes use the selected output layer and remember the last choice. PinRec and DevRec retain their dedicated layers. Store the output layer in PCell parameters so identical routes on different layers remain distinct variants.

## 2026-10-26 · Cross-GDS copying and legacy PCell recovery

- Restore matching legacy local Taper and straight-waveguide references in memory when opening the original GDS, without writing the source. Add validation of the original-file workflow: select a subcell in the Cells tree, create a new Layout before copying, paste and save/reopen.
- Recover legacy Waveguides identified by PCell context even when route properties are missing or cells were renamed, preventing empty waveguides after copying to another GDS.
- Compare every cell's layers, text, PinRec, properties and child hierarchy before automatic recovery. Retain cached geometry when the current implementation differs.
- Add `JNU_MWP_tools/release/repair_cross_gds_layout.py` to save a repaired copy while preserving the source. Restore matching local Taper, straight and Waveguide references; retain unmatched devices as static cells and verify the saved GDS by rereading it.

## 2026-10-23 · Waveguide group length difference

- Add group totals and per-device counts of discrete 90° bends to length-difference results, including array copies. List continuous spiral arms separately and mark unavailable historical route data as unknown.
- Place waveguide selection prompts and length results toward the center-right of the current screen, within its available area.
- Fix the Close buttons in length and length-difference results and the Cancel button during group selection by handling the Qt clicked signal argument before closing the dialog.
- Calculate Waveguide Length Difference now prompts for two groups in sequence. Select the first group and click OK, then select the second group and confirm. Each group supports multiple waveguides, ordinary Spirals and array copies; the result compares the group totals.
- The selection prompt leaves the layout interactive and clears the selection after confirming group 1. Results retain group details, widths and bend parameters. Composite Waveguide tapers remain excluded; a composite-width Spiral cancels the entire calculation.

## 2026-10-22 · V1.7 development branch

- Merge MMI naming updates into main through PR #4 and rename the development branch to `JNU_MWP_PDK_V1.7`, updating the menu version and default push target.

## 2026-10-22 · V1.6 development branch

- Merge V1.5 into main through PR #3 and rename the development branch to `JNU_MWP_PDK_V1.6`. Update the menu version and default development push target.

## 2026-10-22 · Terminator device names

- Use ASCII `NxM` instead of `N*M` or `N×M` for all five MMIs, synchronizing whitebox filenames, top cells, library names and blackboxes while retaining geometry and ports.
- Rename `1310_TE_Terminator` to `1310_500nm_TE_terminator`, `1550_TE_Terminator` to `1550_500nm_TE_terminator`, and `1550_2um_terminator` to `1550_2um_TE_terminator`. Synchronize whitebox filenames, top cells, library names and blackboxes, preserving geometry, ports and text.
- Require fixed-device changes to be committed and pushed to both the SOI PDK and independent Library repositories in the maintenance skill.

## 2026-10-20 · Configurable PinRec recognition layer

- Rename the display label of layer 2/0 from `Si - 90 nm rib` to `Si - 70nm etch`.
- Add an editable PinRec recognition layer shared by all three Path to Waveguide tabs. Default to `1/10`, remember the layer/datatype setting and use it to find ports for endpoint snapping. Invalid input blocks conversion. Generated waveguides retain their pins on the SOI standard layer.

## 2026-10-19 · V1.5 development branch

- Merge V1.4 into main through PR #2, then increment and rename the development branch to `JNU_MWP_PDK_V1.5` from the merged main. Show V1.5 in the menu and use this branch for subsequent development pushes.

## 2026-10-19 · Blackbox optical port straights

- Update the maintenance workflow: after a successful merge into main, increment the minor version and rename the development branch, updating the current menu version, documentation links and default push target.
- Display BlackBox (998/0) with orange diagonal hatching so device labels remain visible. Migrate old solid or outline styles at startup, in new views and on reload, including views using EBeam technology.
- Fix the runtime library loader rebuilding new blackboxes as solid Si blocks. Load the generated GDS layers and hierarchy directly, and verify registered and placed cells against the on-disk geometry.
- All 31 fixed blackboxes now retain a 0.2 µm constant-width Si straight at each optical port. PinRec stays at the outer end with its original position, direction, width and name. The rectangular body uses the existing BlackBox (998/0) layer and ends at the inner end of the straights. DevRec and device-name labels are retained.
- Full blackbox synchronization after whitebox updates uses the same generation rules. Blackboxes exclude internal device geometry and public PCells.

## 2026-10-16 · Consistent fixed-device names

- Rename `Crossing4` to `1550_crossing4`. Align filenames and top-cell names of all five EBeam-derived whiteboxes with their library names, preserving geometry, ports and all text, and synchronize the corresponding blackboxes.
- Keep loader compatibility with legacy EBeam whitebox filenames. Cells already placed in existing layouts are not rewritten automatically.

## 2026-10-15 · Bilingual menus and Spiral lengths

- Calculate Waveguide Length Difference also supports ordinary `Paperclip_Spiral` and `Archimedean_Spiral` instances. Select exactly two supported instances, including mixed selections with Waveguides, to compare actual total lengths and view width and bend parameters. Selecting a composite-width Spiral shows an error and cancels the entire calculation.
- Calculate Waveguide Length now includes ordinary `Paperclip_Spiral` and `Archimedean_Spiral` instances alongside Waveguides, reporting actual centerline lengths, widths and bend parameters. Inner straight lengths and target lengths are not treated as totals. If the selection contains a composite-width Spiral, show an error and cancel the entire calculation without reporting a partial total.
- Match the TFLN PDK menu style by showing Chinese / English together on each line for Waveguides, Layout, DRC and maintenance actions. Remove the Language switch and clean up its old entries during reload while preserving shortcuts.

## 2026-10-14 · PinRec in Layer Exclude

- Add a PinRec (1/10) keep option to Layer Exclude, checked by default on first use and after upgrading. Subsequent uses remember the selection. Keeping the layer preserves port Paths and port-name Text; unchecking it removes the layer.

## 2026-10-13 · Waveguide lengths and parameter details

- Rename the top-level menu to `JNU_MWP_SOI_PDK V1.4` and the technology to `JNU_MWP_SOI_PDK`. Update startup loading, library technology associations and release tools; migrate the previous technology selection and recent-file associations while retaining shortcuts.
- Add Waveguides → Calculate Waveguide Length Difference. Select exactly two Waveguide instances to show their lengths, absolute difference and parameters. Composite comparisons exclude tapers and report constant-width sections separately by physical width. Support bilingual results, reopened GDS and a separate persisted window size.
- Support composite Waveguides by totaling constant-width sections separately for each physical width. Exclude taper sections, include constant-width transitions, and explain the exclusion in the results with the omitted length. Single-width and composite Waveguides can be selected together.
- Show each Waveguide's width, bend type and relevant parameters: Circular radius; Bezier radius, B and maximum/minimum curvature radii; Euler maximum/minimum curvature radii and effective radius.
- Retain the total and individual lengths for multiple selections, with copy counts and subtotals for arrays. Results support scrolling, copying, English and Simplified Chinese.
- Recover historical parameters from cell names and Text after reopening GDS. Missing parameters are shown as “Not stored” rather than replaced by current defaults.

## 2026-10-12 · V1.4 development branch

- Bring V1.3 up to date with `main`, including the centered dual-band TE edge-coupler blackbox, and rename the development branch to `JNU_MWP_PDK_V1.4`.
- Add changelog links to both READMEs and dated Chinese and English update pages with language switching.
- Update the fixed-device counts in the READMEs and library feature cards to 31.
- Rename the Simplified Chinese Snap components menu label from “对齐器件” to “吸附器件”.
- Add Waveguides → Calculate Waveguide Length to total the smoothed centerline lengths of selected single-width Waveguide instances, with instance count and totals in µm/mm. Reject the entire selection if it includes composite-width waveguides or other objects. Both menu and results support English and Simplified Chinese.

## 2026-10-10 · v1.3 libraries and waveguide fixes

- Fix short port straights being simplified in `Pcell_Waveguide_Bump`. Generate the inner and outer arc boundaries directly, retain 20 nm constant-width straights at both ports, align the port faces with PinRec centers, and keep tangent joins.
- Cap the bump angle at 149° to prevent arcs folding past the ports. Readonly parameters report the actual extra length when the requested length exceeds this limit.
- Synchronize 31 fixed blackboxes: add `1310_4×4_MMI` and `1550_3.2um-MFD_TE_edge_coupler`, and replace the dual-band edge coupler with `1550_1310_3.2um-MFD_TE_edge_coupler`.
- Update both library display versions to v1.3 while retaining the stable names `JNULib` and `JNULib_BlackBox`.
- Correct the centered position of the dual-band TE edge-coupler blackbox.

## 2026-10-08 · Menu callbacks and legacy layout migration

- Fix Python callback syntax errors when the installation path contains an apostrophe, restoring menu actions and keyboard shortcuts.
- Add a migration tool for legacy `JNULib` PCell references that appear as `<defunct>` because of old names, retaining a backup during migration.

## 2026-10-01 · Devices, waveguide recovery, and installation

- Fix copied Waveguide PCells reverting to a bare `Waveguide` name after saving and reopening, and improve PCell recovery when opening layouts in the GUI.
- Increase the Path to Waveguide dialog font size and add Simplified Chinese translations.
- Add `Crossing4`, `1310_TE_Terminator`, `1550_TE_Terminator`, `1310_Ybranch`, `1550_Ybranch`, and the editable `Pcell_Waveguide_Bump`.
- Consolidate fixed whiteboxes in `pymacros/JNU_MWP_gds` and move their canonical sources to the separate authorized library. The public PDK contains no fixed whitebox GDS.
- Remove all PCells from the fixed blackbox library, leaving fixed-device footprints and ports.
- Check for updates at KLayout startup on `main` installations, with an update button. Development branches skip prompts, and unavailable networks are ignored.
- Add the university logo, language buttons, and feature map to the READMEs. Move detailed instructions to a separate user guide and group installation steps with AI prompts.

## 2026-09-30 · PCell names and interface language

- Prefix public `JNULib` parametric device names with `Pcell_`.
- Add English and Simplified Chinese options, defaulting to English. Menu and PCell parameter translations take effect after restarting.
- Update whitebox and blackbox library display versions to v1.2 while keeping their registration names stable.
- Begin fixing lost parameterized names in copied Waveguide PCells.

## 2026-09-29 · Default shortcuts

- Bind and persist default JNU shortcuts during installation.
- Migrate legacy blank shortcut settings once.

## 2026-09-28 · Waveguide conversion and direct download

- Allow Path to Waveguide to accept Manhattan Paths on any layer; Waveguide to Path always returns a Path on Si `1/0`.
- Synchronize fixed blackboxes with updates from the separate device library.
- Make the README installer link download the `.lym` file directly.

## 2026-09-24 · Ports and installer

- Standardize PinRec paths to a physical 20 nm length and handle global port directions on rotated instances correctly.
- Add the installer macro that can be dropped into KLayout, plus installation, update-check, and whitebox-update menus.

## 2026-09-21 · Installation paths and port boundaries

- Remove the duplicate technology directory and use the package's technology configuration.
- Improve installation across drives and preview the installation target.
- Generate Make Pins for Cell ports from physical device boundaries to avoid offsets caused by using DevRec boundaries.
- Add clickable Chinese and English feature maps linked to their instructions.

## 2026-09-20 · Public installation and fixed blackboxes

- Make installation paths portable and use Git clones with directory junctions.
- Include fixed blackboxes in the public repository and install fixed whiteboxes through separate authorization.
- Add AI installation and update prompts, a feature overview, bilingual instructions, and issue-reporting links.
- Document the local whitebox directory and its distribution boundary.

## 2026-09-03 · Device connection and maintenance

- Update menus, DRC, and reload behavior, and add Cell Connect by Waveguide.
- Add the project's MIT license notice.

## 2026-08-03 · Waveguides, spirals, and DRC

- Improve waveguide recovery, spiral port geometry, native DRC editing and execution, and reload behavior.
- Refine shared bend geometry and related regression checks.

## 2026-07-27 · Initial public version

- Import the JNU MWP SOI PDK source and technology configuration.
- Add Chinese and English READMEs.
