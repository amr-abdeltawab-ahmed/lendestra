// A file of its own: the content security policy allows no inline scripts.
// Display only, and no request leaves this site.
const hidden = () => () => null
SwaggerUIBundle({
  url: '/api/v1/schema',
  dom_id: '#docs',
  supportedSubmitMethods: [],
  validatorUrl: null,
  // Nothing can be sent from here, so there is nothing to sign in for.
  plugins: [{ wrapComponents: { authorizeBtn: hidden, authorizeOperationBtn: hidden } }],
})
