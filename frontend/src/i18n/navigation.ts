import { createNavigation } from "next-intl/navigation";

import { routing } from "./routing";

// Link, redirect, usePathname and useRouter that add the locale to the URL automatically.
// Across the app, import links from here, not from next/link.
export const { Link, redirect, usePathname, useRouter } =
  createNavigation(routing);
