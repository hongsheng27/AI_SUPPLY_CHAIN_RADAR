export type NavigationItem = {
  href: string;
  label: string;
  // Pages that belong to this item without sitting under its address.
  also: string[];
};

export const navigationItems: NavigationItem[] = [
  { href: "/", label: "Theses", also: ["/theses"] },
  { href: "/ask", label: "Ask", also: [] },
  { href: "/graph", label: "Graph", also: ["/nodes"] },
  { href: "/companies", label: "Companies", also: [] },
  { href: "/sources", label: "Documents", also: [] },
];
