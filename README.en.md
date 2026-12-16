<p align="right">
  <a href="README.md"><img src="docs/assets/readme/lang-zh.svg" alt="简体中文" height="30"></a>
  <a href="README.en.md"><img src="docs/assets/readme/lang-en-active.svg" alt="English (current)" height="30"></a>
</p>

<p align="center"><img src="docs/assets/readme/jinan-university-logo.png" alt="Jinan University logo" width="340"></p>

# JNU-MWP-SOI-PDK

**Current version V1.17**

A KLayout silicon photonics PDK from the Photonics Integration Research Center, Jinan University. It provides the `JNU_MWP_SOI_PDK` technology, parametric devices, fixed devices grouped by wavelength, waveguide tools, and DRC. The top-level menu shows `JNU_MWP_SOI_PDK V1.17`. The public repository works independently with ten PCell types, two fixed markers and 36 fixed blackboxes; 36 fixed whitebox GDS files are available through a separately authorized library.

**[Technical handbook V1.10 (Chinese, 2026-11-16)](https://github.com/Jinan-Photonics-Integration-Center/JNU-MWP-SOI-PDK/releases/tag/handbook-v1.10-20261116)** · **[Changelog and update dates](CHANGELOG.en.md)**

## Libraries and existing layouts

Choose **JNULib** by wavelength and type. The 1550nm group contains 26 devices and the 1310nm group contains 11. The public groups say **black-box**. Installing the authorized whiteboxes adds two more groups. Both bands share one dual-band edge coupler GDS. Choose the **JNULib** entry marked **Pcell components** for ten parametric devices and two fixed markers, `Edge_coupler_maker` and `Dicing_maker`.

Device names omit wavelength and Pcell prefixes. Select the correct band for `PBS`. The 1310nm device has four optical ports and the 1550nm device has three.

**Back up your layout before upgrading.** Old references may become Defunct or go missing. Use an AI agent to migrate a copy, then verify ports, connectivity and layout integrity. Select “Do not show this notice again” to dismiss this release’s startup notice permanently.

<a id="git-clone-installation-windows"></a>
## Installation and updates

### Windows: install from KLayout

Install KLayout and [Git](https://git-scm.com/downloads) first.

1. **[Download Install_JNU_PDK.lym](https://github.com/Jerry-behappy/JNU-MWP-SOI-PDK/releases/download/installer-macro/Install_JNU_PDK.lym)**.
2. Drop the `.lym` file into the KLayout you normally use. In **Macro Development**, select **Install JNU PDK**, click the green **Run** button, then **安装 (Install)**.
3. Restart KLayout, select the `JNU_MWP_SOI_PDK` technology, and confirm the top-level menu and both libraries appear.

The macro reads KLayout's actual user directory, clones the default branch, and creates a directory junction; KLayout and the source clone may reside on different drives. You can also use the AI installation prompt below.

If you clone directly into `salt/JNU-MWP-SOI-PDK` under your KLayout user directory, restart KLayout to load the package. If the technology or menu disappears after updating an older installation, run `.\Install_Cloned_PDK.ps1 -KLayoutHome "your KLayout user directory"` from the clone root to repair the junction, then restart.

### Install or update with an AI agent

Copy these prompts into an AI agent **that can access local files and run commands**. It should inspect the current installation and preserve other PDKs, private GDS, and local changes.

**Installation prompt**

> Install https://github.com/Jerry-behappy/JNU-MWP-SOI-PDK in the KLayout I normally use. Find KLayout's actual user directory and install through a Git clone and directory junction. Preserve existing PDKs, private GDS, and local changes. Restart afterward and verify the technology, libraries, and function menu.

**Update prompt**

> Update the JNU-MWP-SOI-PDK installed in my current KLayout. Find the active Git clone and safely fast-forward its current branch. Preserve local changes and private GDS. Verify the libraries and menu afterward, and tell me whether a restart is required.

<a id="updates-and-whitebox-gds"></a>
### Updates, language, and whiteboxes

- A `main` installation checks GitHub for updates at startup. Click **Update now** in the prompt or use **JNU_MWP_SOI_PDK V1.17 → Check for PDK Updates**. Development branches do not show automatic update prompts. Restart KLayout after updating.
- Authorized users can choose **JNU_MWP_SOI_PDK V1.17 → Install / Update Whitebox Library** to install 36 fixed whiteboxes from the separate [JNU-MWP-SOI-Library](https://github.com/Jinan-Photonics-Integration-Center/JNU-MWP-SOI-Library). This public PDK repository contains no whitebox GDS.

## Features and user guide

The optional [local MCP server](docs/SOI_MCP.md) lets Codex find devices, connect named ports, generate and preview GDS files, measure waveguide lengths, and run native KLayout DRC.

**Click any card below to open its section in the [detailed user guide](docs/USER_GUIDE.md#english-user-guide).**

<table>
  <tr><th colspan="2">JNU-MWP-SOI-PDK · Feature Map</th></tr>
  <tr>
    <td width="50%"><a href="docs/USER_GUIDE.md#en-devices"><img src="docs/assets/features/devices-en.svg" width="520" alt="Libraries and PCells"></a></td>
    <td width="50%"><a href="docs/USER_GUIDE.md#en-waveguides"><img src="docs/assets/features/waveguides-en.svg" width="520" alt="Waveguide design"></a></td>
  </tr>
  <tr>
    <td width="50%"><a href="docs/USER_GUIDE.md#en-connections"><img src="docs/assets/features/connections-en.svg" width="520" alt="Connecting and aligning devices"></a></td>
    <td width="50%"><a href="docs/USER_GUIDE.md#en-layout-tools"><img src="docs/assets/features/layout-en.svg" width="520" alt="Layout utilities"></a></td>
  </tr>
  <tr>
    <td width="50%"><a href="docs/USER_GUIDE.md#en-drc"><img src="docs/assets/features/drc-en.svg" width="520" alt="Design rule checking"></a></td>
    <td width="50%"><a href="docs/USER_GUIDE.md#en-installation"><img src="docs/assets/features/setup-en.svg" width="520" alt="Installation and maintenance"></a></td>
  </tr>
</table>

[Report an issue](https://github.com/Jerry-behappy/JNU-MWP-SOI-PDK/issues) · [License](LICENSE.md)

This project was developed with reference to [SiEPIC PDK](https://github.com/SiEPIC/SiEPIC_EBeam_PDK) and [SiEPIC-Tools](https://github.com/SiEPIC/SiEPIC-Tools).
