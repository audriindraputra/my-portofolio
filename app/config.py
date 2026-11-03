import os

# Public address of the deployed site. Every absolute link (canonical, sitemap, social
# previews) and the path prefix of the frozen build derive from this one value.
# Moving to a custom domain later means changing it here (or setting SITE_URL).
SITE_URL = os.environ.get("SITE_URL", "https://audriindraputra.github.io/my-portofolio/")
