# Release notes

## v0.1 · Memphis Edition · Concept preview

The first public build includes the animated Windows Memphis Start menu, a 28-pixel taskbar, Quick Launch, a volume control and calendar, a classic Display Properties dialog, and the 32:9 centered layout. Both beach wallpapers are included.

### Tested

- Omarchy 4 with Lua Hyprland in VirtualBox at 5120 × 1440.
- Start menu navigation, Run, application launch, minimizing and restoring a window, Show Desktop, volume changes and switching wallpapers.
- Restoring the stock bar and dock, with the original shell configuration restored byte for byte on the test VM.

### Preview limits

- The taskbar uses the widest display. Test multi-monitor setups before daily use.
- The network, search and power controls use Omarchy panels.
- The music browser needs a separately configured read-only library mount.
- The pixel wallpaper uses a 2172 × 724 source. Display Properties renders its dithering at the monitor resolution.
