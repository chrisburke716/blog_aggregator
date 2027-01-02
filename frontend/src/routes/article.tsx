import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Chip from '@mui/material/Chip';
import Container from '@mui/material/Container';
import Link from '@mui/material/Link';
import Skeleton from '@mui/material/Skeleton';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { createRoute, useCanGoBack, useRouter } from '@tanstack/react-router';
import { useEffect } from 'react';
import { useDocument, useDocumentAction, useMarkOpened, useOpenNote } from '../api/documents';
import { NavLink } from '../components/NavLink';
import { ArticleActions } from '../features/articles/ArticleActions';
import { ArticleContent } from '../features/articles/ArticleContent';
import { LinkedArticles } from '../features/articles/LinkedArticles';
import { LinkedFrom } from '../features/articles/LinkedFrom';
import { SourceLine } from '../features/articles/SourceLine';
import { formatScore } from '../format';
import { openExternalApp } from '../openExternalApp';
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
  const router = useRouter();
  const canGoBack = useCanGoBack();
  return (
    <Container maxWidth="md">
      <Stack spacing={3}>
        {/* Articles open from Suggestions and from Feeds, so go back to wherever that was; a direct visit gets `/`. */}
        <NavLink
          to="/"
          sx={{ alignSelf: 'flex-start' }}
          onClick={(e) => {
            if (!canGoBack || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button !== 0) return;
            e.preventDefault();
            router.history.back();
          }}
        >
          Back
        </NavLink>
        {/* key: a Save or Notes error must not follow to the next article. */}
        {Number.isInteger(id) && id > 0 ? <ArticleView key={id} id={id} /> : <NotFound />}
      </Stack>
    </Container>
  );
}

function ArticleView({ id }: { id: number }) {
  const { data: doc, error, isPending, isFetching, refetch } = useDocument(id);
  const act = useDocumentAction();
  const note = useOpenNote();
  const { mutate: markOpened } = useMarkOpened();
  const loadedId = doc?.id;
  // Syncs the server's opened flag with the article being on screen. `opened` is idempotent, so StrictMode's
  // second run is harmless, and a failure only loses a flag nothing shows yet.
  useEffect(() => {
    if (loadedId !== undefined) markOpened(loadedId);
  }, [loadedId, markOpened]);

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
        <SourceLine doc={doc} author={doc.author} variant="body1" />
        <LinkedFrom docs={doc.linked_from} />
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
        <Stack direction="row" spacing={1}>
          <ArticleActions
            doc={doc}
            // Dismiss belongs to triage lists; here it shows only so a dismissed article can be undismissed.
            actions={doc.triage === 'dismissed' ? ['save', 'dismiss', 'done'] : ['save', 'done']}
            disabled={act.isPending}
            onAction={(action) => act.mutate({ id: doc.id, action })}
          />
          <Button
            variant="outlined"
            size="small"
            disabled={note.isPending}
            onClick={() => note.mutate(doc.id, { onSuccess: (url) => openExternalApp(url) })}
          >
            Notes
          </Button>
        </Stack>
        {act.error && <Alert severity="error">{act.error.message}</Alert>}
        {note.error && <Alert severity="error">{note.error.message}</Alert>}
      </Stack>
      {doc.content_html ? (
        <ArticleContent html={doc.content_html} url={doc.url} />
      ) : (
        <Stack spacing={2} sx={{ alignItems: 'flex-start' }}>
          {doc.excerpt && <Typography>{doc.excerpt}</Typography>}
          <Link href={doc.url} target="_blank" rel="noopener noreferrer">
            Read the full article on the site
          </Link>
        </Stack>
      )}
      <LinkedArticles links={doc.links} />
    </Stack>
  );
}

function NotFound() {
  return <Typography variant="h1">Article not found</Typography>;
}
