import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Chip from '@mui/material/Chip';
import Container from '@mui/material/Container';
import Link from '@mui/material/Link';
import Skeleton from '@mui/material/Skeleton';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { createRoute } from '@tanstack/react-router';
import { useDocument } from '../api/documents';
import { NavLink } from '../components/NavLink';
import { ArticleContent } from '../features/articles/ArticleContent';
import { formatDate, formatScore } from '../format';
import { rootRoute } from './__root';

export const articleRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/articles/$documentId',
  component: ArticlePage,
});

function ArticlePage() {
  const { documentId } = articleRoute.useParams();
  // Number() alone would accept '1e2' or '0x10'.
  const id = /^\d+$/.test(documentId) ? Number(documentId) : NaN;
  return (
    <Container maxWidth="md">
      <Stack spacing={3}>
        <NavLink to="/" sx={{ alignSelf: 'flex-start' }}>
          Back to all feeds
        </NavLink>
        {Number.isInteger(id) && id > 0 ? <ArticleView id={id} /> : <NotFound />}
      </Stack>
    </Container>
  );
}

function ArticleView({ id }: { id: number }) {
  const { data: doc, error, isPending, isFetching, refetch } = useDocument(id);

  // Also covers Retry before the first success: a query that never had data goes back to `pending` on refetch.
  if (isPending)
    return (
      <Stack spacing={2} role="status" aria-label="Loading article">
        <Skeleton variant="text" height={56} />
        <Skeleton variant="text" width="40%" />
        <Skeleton variant="rounded" height={320} />
      </Stack>
    );
  if (error)
    return (
      <Alert
        severity="error"
        action={
          // Reached when a refetch fails after an earlier success: the query keeps its data and stays in `error`.
          <Button color="inherit" size="small" disabled={isFetching} onClick={() => refetch()}>
            {isFetching ? 'Retrying…' : 'Retry'}
          </Button>
        }
      >
        Couldn&apos;t load the article ({error.message})
      </Alert>
    );
  if (doc === null) return <NotFound />;

  return (
    <Stack spacing={3} component="article">
      <Stack spacing={1}>
        <Typography variant="h1">{doc.title ?? 'Untitled'}</Typography>
        <Typography color="text.secondary">
          {[doc.feed_title, doc.author, formatDate(doc.published_at)].filter(Boolean).join(' · ')}
        </Typography>
        {doc.scores.length > 0 && (
          <Stack direction="row" sx={{ flexWrap: 'wrap', gap: 1 }}>
            {doc.scores.map((s) => (
              <Chip
                key={s.topic}
                size="small"
                variant="outlined"
                label={`${s.name} ${formatScore(s.score)}`}
                title="Topic relevance score"
              />
            ))}
          </Stack>
        )}
        <Link href={doc.url} target="_blank" rel="noopener noreferrer" sx={{ alignSelf: 'flex-start' }}>
          Open original
        </Link>
      </Stack>
      {doc.content_html ? (
        <ArticleContent html={doc.content_html} />
      ) : (
        <Stack spacing={2} sx={{ alignItems: 'flex-start' }}>
          {doc.excerpt && <Typography>{doc.excerpt}</Typography>}
          <Link href={doc.url} target="_blank" rel="noopener noreferrer">
            Read the full article on the site
          </Link>
        </Stack>
      )}
    </Stack>
  );
}

function NotFound() {
  return <Typography variant="h1">Article not found</Typography>;
}
