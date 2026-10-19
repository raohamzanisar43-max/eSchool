from .api import Router

# Shared by every view module; saas.urls imports the views so their routes register here.
router = Router()
