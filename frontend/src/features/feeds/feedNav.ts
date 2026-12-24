import ListItemButton from '@mui/material/ListItemButton';
import { createLink } from '@tanstack/react-router';
import type { ListSort } from '../../api/documents';

// The List components are divs, not ul: the items are links, and a ul may only hold li.
export const NavItem = createLink(ListItemButton);
// Exact, and ignoring ?page=, so only the page you're on is marked current.
export const activeOptions = { exact: true, includeSearch: false };
// Top is a reading mode, so it follows you across feeds; the page number doesn't.
export const keepSort = (prev: { sort?: ListSort }) => ({ sort: prev.sort });
