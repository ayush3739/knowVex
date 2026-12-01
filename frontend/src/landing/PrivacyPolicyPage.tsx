import { useEffect } from 'react'
import { ShieldCheck, Lock, Trash2, ArrowLeft } from 'lucide-react'
import Navbar from './components/Navbar'
import Footer from './components/Footer'
import { navigate } from '../lib/navigation'

const COMMITMENTS = [
  {
    icon: ShieldCheck,
    title: 'Zero Model Training',
    description:
      'Your uploaded documents, prompts, and conversations are never used to train, fine-tune, or improve any AI or foundation models.',
  },
  {
    icon: Lock,
    title: 'Strict Account Isolation',
    description:
      'Every document, vector embedding, and chat session is scoped to your authenticated account and is never shared across users.',
  },
  {
    icon: Trash2,
    title: 'Full Deletion Control',
    description:
      'Deleting a document permanently removes its database records, chunk embeddings, uploaded source file, and local BM25 index.',
  },
]

const SECTIONS = [
  {
    id: 'information-we-collect',
    title: '1. Information We Collect',
    intro:
      'We collect only the minimum information required to operate KnowVex and deliver accurate, citation-grounded answers:',
    items: [
      {
        label: 'Account Information',
        text: 'Your name, email address, and authentication credentials (or OAuth profile identifiers from Google/GitHub) when you register or sign in.',
      },
      {
        label: 'Uploaded Documents & Indexes',
        text: 'Files you upload (PDF, DOCX, Markdown, TXT), along with the text chunks, vector embeddings, and keyword indexes generated so you can search them.',
      },
      {
        label: 'Conversations & Feedback',
        text: 'Chat messages, linked document references, and optional thumbs-up/down feedback you submit inside your workspace.',
      },
      {
        label: 'Operational & Quota Telemetry',
        text: 'Basic request metadata (timestamps, token counts, latency, and daily query/document counts) used to enforce plan quotas and maintain reliability.',
      },
    ],
  },
  {
    id: 'how-we-use-data',
    title: '2. How We Use Your Data (and What We Never Do)',
    intro: 'Your data is processed strictly to provide the KnowVex service you requested:',
    items: [
      {
        label: 'No AI Training on Your Content',
        text: 'We do not use your documents, queries, or generated responses to train our own models or third-party AI models.',
      },
      {
        label: 'No Selling or Advertising',
        text: 'We never sell, rent, or trade your personal information or document contents to advertisers, data brokers, or third parties.',
      },
      {
        label: 'Purpose-Bound Processing',
        text: 'Documents are parsed, chunked, and embedded solely so KnowVex can retrieve relevant passages and cite them in your answers.',
      },
    ],
  },
  {
    id: 'ai-providers',
    title: '3. AI Inference & Sub-Processors',
    intro:
      'To generate embeddings, rerank passages, and synthesize answers, KnowVex sends only the necessary query and retrieved excerpts to configured inference providers:',
    items: [
      {
        label: 'LLM & Embedding APIs',
        text: 'Depending on your active routing configuration, requests may be processed via API providers (such as Groq, Google Gemini, Jina AI, Cohere, or Cloudflare) or a self-hosted local Ollama instance.',
      },
      {
        label: 'Optional Web Search',
        text: 'If web search is enabled for a query, only the search query (never your private uploaded documents) is sent to the web search provider.',
      },
      {
        label: 'API-Level Privacy',
        text: 'Inference calls are executed over encrypted HTTPS using server-side API endpoints rather than consumer chat interfaces.',
      },
    ],
  },
  {
    id: 'security-isolation',
    title: '4. Data Storage, Security & Isolation',
    intro: 'We apply standard technical safeguards to protect your workspace:',
    items: [
      {
        label: 'Tenant Isolation',
        text: 'Database queries for documents, chunks, sessions, and messages are filtered by your authenticated user ID.',
      },
      {
        label: 'Credential Protection',
        text: 'Passwords are stored using cryptographic hashing, and refresh tokens are stored hashed with HttpOnly cookie protection.',
      },
      {
        label: 'Log Hygiene',
        text: 'Application logs exclude passwords, API keys, and raw user credentials.',
      },
    ],
  },
  {
    id: 'retention-rights',
    title: '5. Data Retention & Your Rights',
    intro: 'You remain in full control of your data at all times:',
    items: [
      {
        label: 'Delete Documents Anytime',
        text: 'Removing a document from the Documents view deletes its database record, vector chunks, uploaded file on disk, and BM25 index.',
      },
      {
        label: 'Delete Conversations',
        text: 'You can delete individual chat sessions and their message history directly from the sidebar.',
      },
      {
        label: 'Access & Account Removal',
        text: 'You may request access to, correction of, or full deletion of your account data at any time.',
      },
    ],
  },
  {
    id: 'cookies',
    title: '6. Cookies & Local Storage',
    intro:
      'KnowVex uses only essential storage needed for authentication and interface preferences:',
    items: [
      {
        label: 'Authentication Cookies',
        text: 'An HttpOnly refresh_token cookie keeps your session signed in securely without exposing tokens to client-side scripts.',
      },
      {
        label: 'UI Preferences',
        text: 'Local storage saves non-sensitive preferences such as your light/dark theme selection. We do not use third-party advertising or cross-site tracking cookies.',
      },
    ],
  },
  {
    id: 'contact',
    title: '7. Updates & Contact',
    intro:
      'If we make material changes to this Privacy & Data Policy, we will update the effective date at the top of this page. For privacy questions or data deletion requests, reach out via the KnowVex GitHub repository or support contact.',
    items: [],
  },
]

export default function PrivacyPolicyPage() {
  useEffect(() => {
    window.scrollTo(0, 0)
  }, [])

  return (
    <div className="relative min-h-screen flex flex-col bg-background text-foreground antialiased selection:bg-primary/30 selection:text-foreground overflow-hidden">
      {/* Ambient Glow */}
      <div
        className="pointer-events-none fixed -left-[20%] top-[15%] h-[700px] w-[700px] rounded-full bg-blue-500/10 dark:bg-blue-500/15 blur-[150px] z-0"
        aria-hidden="true"
      />
      <div
        className="pointer-events-none fixed -right-[15%] top-[55%] h-[550px] w-[550px] rounded-full bg-blue-600/5 dark:bg-blue-500/10 blur-[130px] z-0"
        aria-hidden="true"
      />

      <div className="relative z-10 flex flex-col min-h-screen">
        <Navbar />

        <main className="flex-1 pt-28 pb-24">
          <div className="mx-auto max-w-4xl px-6 md:px-12">
            {/* Back link */}
            <button
              type="button"
              onClick={() => navigate('/')}
              className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground hover:text-foreground transition-colors mb-8"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Back to home
            </button>

            {/* Header */}
            <header className="mb-12">
              <p className="font-mono text-[11px] uppercase tracking-[0.12em] text-primary mb-3">
                Privacy &amp; Data Policy
              </p>
              <h1
                className="text-3xl md:text-5xl font-bold tracking-tight text-foreground mb-4"
                style={{ fontFamily: "'DM Sans', sans-serif" }}
              >
                Your documents stay yours.
              </h1>
              <p className="text-muted-foreground text-base md:text-lg leading-relaxed max-w-2xl">
                We built KnowVex so you can research private documents with confidence. We never
                train AI models on your files, never sell your data, and let you delete everything
                permanently at any time.
              </p>
              <p className="mt-4 font-mono text-xs text-muted-foreground">
                Effective date: December 1, 2026
              </p>
            </header>

            {/* At-a-glance commitment cards */}
            <section aria-label="Core privacy commitments" className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-14">
              {COMMITMENTS.map((item) => {
                const Icon = item.icon
                return (
                  <div
                    key={item.title}
                    className="rounded-xl border border-border bg-card/60 backdrop-blur-sm p-5 flex flex-col gap-2.5"
                  >
                    <div className="h-8 w-8 rounded-lg bg-primary/10 text-primary flex items-center justify-center">
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </div>
                    <h2 className="text-sm font-semibold text-foreground">{item.title}</h2>
                    <p className="text-xs text-muted-foreground leading-relaxed">
                      {item.description}
                    </p>
                  </div>
                )
              })}
            </section>

            {/* Policy sections */}
            <div className="space-y-10 border-t border-border pt-10">
              {SECTIONS.map((section) => (
                <section key={section.id} id={section.id} className="scroll-mt-24">
                  <h2 className="text-lg md:text-xl font-semibold text-foreground mb-3">
                    {section.title}
                  </h2>
                  <p className="text-sm text-muted-foreground leading-relaxed mb-4">
                    {section.intro}
                  </p>
                  {section.items.length > 0 && (
                    <ul className="space-y-2.5 pl-1">
                      {section.items.map((item) => (
                        <li
                          key={item.label}
                          className="flex items-start gap-2.5 text-sm text-muted-foreground leading-relaxed"
                        >
                          <span className="mt-2 h-1.5 w-1.5 rounded-full bg-primary shrink-0" />
                          <span>
                            <strong className="font-medium text-foreground">{item.label}:</strong>{' '}
                            {item.text}
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </section>
              ))}
            </div>
          </div>
        </main>

        <Footer />
      </div>
    </div>
  )
}
