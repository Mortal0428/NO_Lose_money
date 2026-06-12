# Design

## Color Palette

### Base Light Mode (Frosted Card)
- Background: Vibrant abstract mesh gradient (purple-pink-blue)
- Card Background: `rgba(255, 255, 255, 0.45)`
- Border Color: `rgba(255, 255, 255, 0.35)`
- Text Color: `#1d1d1f` (Ink)
- Subtitle Color: `#6e6e73` (Muted Ink)
- Accent Blue: `#0071e3`

### Base Dark Mode (Slate Card)
- Background: Solid slate dark gradient (#121214 to #0f0f11)
- Card Background: `rgba(28, 28, 30, 0.55)`
- Border Color: `rgba(255, 255, 255, 0.08)`
- Text Color: `#f5f5f7` (Ink)
- Subtitle Color: `#86868b` (Muted Ink)
- Accent Neon Blue: `#00d2ff`

### System Accents
- Emergency Stop: `linear-gradient(135deg, rgba(239, 68, 68, 0.7), rgba(185, 28, 28, 0.8))`
- Success / Running Status: `linear-gradient(135deg, rgba(16, 185, 129, 0.7), rgba(4, 120, 87, 0.8))`

## Typography
- Main Font Family: `Outfit, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`
- Monospace Font Family: `"SF Mono", "Fira Code", Consolas, monospace`
- Scale:
  - Title: 1.75rem (28px), Semi-Bold
  - Heading: 1.25rem (20px), Semi-Bold
  - Body Text: 0.95rem (15px), Medium/Regular
  - Caption / Mini Labels: 0.8rem (12px), Regular

## Layout & Components

### Card Style
- Corner Radius: `18px`
- Blur Effect: `backdrop-filter: blur(20px) saturate(160%)`
- Box Shadow: `0 8px 32px 0 rgba(31, 38, 135, 0.12)`
- Border Width: `1px solid`

### Input Fields
- Background: `rgba(255, 255, 255, 0.15)` for light / `rgba(0, 0, 0, 0.2)` for dark
- Rounded Corners: `10px`
- Border: `1px solid rgba(255, 255, 255, 0.25)`
- Focus: `border-color: #0071e3` / `box-shadow: 0 0 0 3px rgba(0, 113, 227, 0.25)`

### Log Console
- Background: `rgba(0, 0, 0, 0.8)`
- Border Radius: `14px`
- Text: `#10b981` (emerald green) and `#f5f5f7` (white) for timestamps
