import Box from '@mui/material/Box';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';

type Props = { followedColor: string; candidateColor: string; lineColor: string };

export function GraphLegend({ followedColor, candidateColor, lineColor }: Props) {
  return (
    <Stack
      role="group"
      aria-label="Legend"
      direction="row"
      spacing={3}
      // On the graph's surface, not the page background: the suggested color is below 3:1 there.
      sx={{
        alignItems: 'center',
        flexWrap: 'wrap',
        bgcolor: 'background.paper',
        borderRadius: 1,
        px: 2,
        py: 1,
      }}
    >
      <Swatch color={followedColor} label="Followed" round />
      <Swatch color={candidateColor} label="Suggested" round />
      <Swatch color={followedColor} label="Between followed feeds" />
      <Swatch color={lineColor} label="To suggested feeds" />
      <Typography variant="body2" color="textSecondary">
        Size: times cited · Hover a feed to see its links · click to pin · double-click to open
      </Typography>
    </Stack>
  );
}

function Swatch({ color, label, round = false }: { color: string; label: string; round?: boolean }) {
  return (
    <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
      <Box
        sx={{
          width: (t) => t.spacing(round ? 1.5 : 2.5),
          height: (t) => t.spacing(round ? 1.5 : 0.375),
          borderRadius: round ? '50%' : 0,
          bgcolor: color,
        }}
      />
      <Typography variant="body2">{label}</Typography>
    </Stack>
  );
}
