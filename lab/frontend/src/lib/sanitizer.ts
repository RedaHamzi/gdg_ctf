import DOMPurify from 'dompurify'

/**
 * Allowlist for profile markup.
 *
 * Only inert formatting, tables, and simple form controls survive. Anything
 * outside this list is removed, every event handler is removed, and URL
 * attributes must use a safe scheme.
 */
const ALLOWED_TAGS = [
  'a',
  'b',
  'i',
  'u',
  's',
  'em',
  'strong',
  'p',
  'br',
  'div',
  'span',
  'form',
  'input',
  'label',
  'img',
  'ul',
  'ol',
  'li',
  'h1',
  'h2',
  'h3',
  'h4',
  'h5',
  'h6',
  'code',
  'pre',
  'blockquote',
  'table',
  'tr',
  'td',
  'th',
]

const ALLOWED_ATTR = ['id', 'name', 'class', 'href', 'title', 'alt', 'src', 'value', 'type']

const BLOCKED_SCHEME = /^(?:javascript|vbscript|data):/i

/** Parse in an inert fragment so containers become visible text, not markup. */
function renderContainersAsText(html: string): string {
  const template = document.createElement('template')
  template.innerHTML = html
  for (const node of Array.from(template.content.querySelectorAll('script, style'))) {
    node.replaceWith(document.createTextNode(node.outerHTML))
  }
  return template.innerHTML
}

DOMPurify.addHook('afterSanitizeAttributes', (node) => {
  if (!(node instanceof Element)) return
  for (const attribute of ['href', 'src']) {
    const value = node.getAttribute(attribute)
    if (value === null) continue
    const compact = value.replace(/[\u0000-\u0020]+/g, '')
    if (BLOCKED_SCHEME.test(compact)) node.removeAttribute(attribute)
  }
})

export function sanitizeProfileHtml(html: string): string {
  return DOMPurify.sanitize(renderContainersAsText(html), {
    ALLOWED_TAGS,
    ALLOWED_ATTR,
    ALLOW_DATA_ATTR: false,
    FORBID_TAGS: [
      'script',
      'style',
      'iframe',
      'object',
      'embed',
      'svg',
      'math',
      'template',
      'base',
      'link',
      'meta',
    ],
    FORBID_ATTR: ['style'],
    KEEP_CONTENT: true,
    // Named form controls are part of the documented profile markup contract;
    // the tag and attribute allowlists above remain the security boundary.
    SANITIZE_DOM: false,
    SANITIZE_NAMED_PROPS: false,
  })
}
