import MuiLink from '@mui/material/Link';
import { createLink } from '@tanstack/react-router';

/** MUI Link driven by the router, so navigation stays client-side and active links get aria-current. */
export const NavLink = createLink(MuiLink);
