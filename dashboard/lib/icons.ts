// The icons, as the inside of an SVG of 24 × 24.
export const ICON = {
  pulse: '<path d="M3 12h4l3-7 4 14 3-7h4"/>',
  home: '<path d="M4 11l8-7 8 7v9h-5v-6H9v6H4z"/>', chart: '<path d="M4 4v16h16M8 15l4-5 3 3 5-7"/>', coins: '<path d="M4 20V9M10 20V4M16 20v-8M21 20H3"/>',
  bottle: '<path d="M10 3h4v4l3 4v10H7V11l3-4zM7 15h10"/>', book: '<path d="M4 5h6a2 2 0 0 1 2 2v13a2 2 0 0 0-2-2H4zM20 5h-6a2 2 0 0 0-2 2v13a2 2 0 0 1 2-2h6z"/>',
  sliders: '<path d="M4 7h9M18 7h2M4 17h2M11 17h9"/><circle cx="15.5" cy="7" r="2.5"/><circle cx="8.5" cy="17" r="2.5"/>', pipes: '<path d="M3 4h6v6H3zM15 14h6v6h-6zM9 7h5a4 4 0 0 1 4 4v3"/>',
  layers: '<path d="M12 3l9 5-9 5-9-5zM3 13l9 5 9-5"/>', drop2: '<path d="M12 3c4 5 6 8 6 11a6 6 0 0 1-12 0c0-3 2-6 6-11z"/>', check: '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6zM8.5 12l2.5 2.5 4.5-5"/>',
  menu: '<path d="M4 7h16M4 12h16M4 17h16"/>', pause: '<path d="M8 5v14M16 5v14"/>', play: '<path d="M7 5l12 7-12 7z"/>', left: '<path d="M5 9a8 8 0 1 1-1 6M5 4v5h5"/>', right: '<path d="M19 9a8 8 0 1 0 1 6M19 4v5h-5"/>',
};
export type IconName = keyof typeof ICON;
