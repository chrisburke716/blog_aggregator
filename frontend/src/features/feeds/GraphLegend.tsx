import Box from '@mui/material/Box';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';

type Props = { followedColor: string; candidateColor: string; lineColor: string };

export function GraphLegend({ followedColor, candidateColor, lineColor }: Props) {
  return (
    <Stack direction="row" spacing={3} sx={{ alignItems: 'center', flexWrap: 'wrap' }}>
      <Swatch color={followedColor} label="Followed" round />
      <Swatch color={candidateColor} label="Not followed" round />
      <Swatch color={followedColor} label="Between followed feeds" />
      <Swatch color={lineColor} label="To suggested feeds" />
      <Typography variant="body2" color="text.secondary">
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
