export type NavigationItem = {
  href: string;
  label: string;
  code: string;
};

export type NavigationGroup = {
  label: string;
  items: NavigationItem[];
};

export const navigationGroups: NavigationGroup[] = [
  {
    label: "Overview",
    items: [{ href: "/", label: "Dashboard", code: "OV" }],
  },
  {
    label: "Research",
    items: [
      { href: "/sources", label: "Sources", code: "SO" },
      { href: "/companies", label: "Companies", code: "CO" },
      { href: "/nodes", label: "Supply-chain nodes", code: "NO" },
      { href: "/graph", label: "Graph Explorer", code: "3D" },
      { href: "/ask", label: "Ask", code: "AI" },
    ],
  },
  {
    label: "Validation",
    items: [
      { href: "/evaluation", label: "Evaluation", code: "EV" },
      { href: "/theses", label: "Theses", code: "TH" },
    ],
  },
  {
    label: "Reporting",
    items: [{ href: "/reports", label: "Weekly reports", code: "WR" }],
  },
];

export const navigationItems = navigationGroups.flatMap((group) => group.items);
