"""The home page read for one need: "What do you need?" in the hero picks a version.

The default page is the blend (no profile, "Just exploring"). A version follows one of the
owner's four resumes: its profile paragraph, its side column (the focus table, in the Skills
section, moved up beside the profile), its experience (pages/experience.py), the order of the
sections (one order for all versions) and the featured work. Name, headline, dates and facts are
the same on every version.
Each version has its own URL (/engineering, /security, /advisory, /ai-agents); the switcher
(brand-profile.js) fetches a version only when the visitor asks for it.
"""
from django.utils.translation import gettext_lazy as _

from .experience import EXPERIENCE, FOCUS

SECTIONS = ('started', 'about', 'services', 'history', 'research', 'talks', 'work', 'skills',
            'interests', 'motivation')


# Every version has the same order, so choosing another moves nothing: the profile, the resume's
# side column (the Skills section, moved up beside the profile), the experience, then the rest
# as on the blend.
VERSION_ORDER = ('started', 'about', 'skills', 'history', 'services', 'work', 'research', 'talks',
                 'interests', 'motivation')


def section_templates(order=SECTIONS):
    return [f'pages/home/{name}.html' for name in order]


PROFILES = {
    'advisory': {
        'need': _('Advise my company'),
        'about': (
            _('Advisor to boards and executive teams on AI adoption: I find where AI pays off, close the gaps that block it (knowledge, measures, information flow, ownership, people) and put agents to work on a base that holds. 16 years in technology, 9+ leading engineering teams.'),
            _("Today I advise Brazilian technology companies as a consultant and fractional CTO, and as co-founder of Forge Innovation, a virtual Chief AI Officer (vCAIO) service; I am also co-founder and shareholder of a quantitative trading firm and teach AI for strategic decisions in an MBA. In 2027 I begin a master's in Media and Technology at UNESP (PPGMIT), on agentic AI interfaces and cognitive work."),
        ),
        'featured': 'whyproof',
    },
    'engineering': {
        'need': _('Scale an engineering team'),
        'about': (
            _('Engineering leader with 16 years in technology and 9+ leading teams. Until 2026 I led engineering at a US cybersecurity company, where my team built an endpoint management platform designed for 1M+ devices per enterprise customer.'),
            _('I led its redesign from a monolith to event-driven microservices in Go on AWS, architected the EDR backend, and earlier led the zero-downtime rebuild of Cloudways (2M+ WordPress installations). I run test-first teams with 90%+ retention and build the harnesses that make AI-assisted development reliable.'),
        ),
        'featured': 'hefesto',
    },
    'security': {
        'need': _('Secure a product'),
        'about': (
            _('Security engineering on the defensive side: compliance, incident response, blue team engineering operations, and SOC automation and implementation. At a US cybersecurity company I led the architecture of its EDR solution and then the team behind an endpoint management platform designed for 1M+ devices per enterprise customer.'),
            _("16 years in technology, 9+ leading engineering teams, with a degree in Cyber Defense. I bring an engineer's toolset to security operations: automation, tested pipelines and security designed into the architecture."),
        ),
        'featured': 'safesphere',
    },
    'ai-agents': {
        'need': _('Put AI agents into production'),
        'about': (
            _('I embed with a team, find the real problem and ship the production system that solves it. 16 years across software engineering, security, data, business intelligence and management let me talk to the CFO, the security lead and the engineers in their own terms.'),
            _('Today I work inside Brazilian companies on AI adoption, directly and as co-founder of Forge Innovation, including harnesses that refactor a legacy codebase. Author of Hefesto, an open-source harness for AI coding agents. In 2027 I begin a master\'s in Media and Technology at UNESP (PPGMIT), on agentic AI interfaces and cognitive work.'),
            _("How I see the shift: AI moves the bottleneck from execution to judgment. Engineering is no longer building the product directly, but building the machine that builds it: the harness and orchestration that develop, improve and maintain the product 24/7. As in Turing's morphogenesis, AI is the activator and the engineer the inhibitor; the value lives in the tension."),
        ),
        'featured': 'hefesto',
    },
}
for _slug, _profile in PROFILES.items():
    _profile['slug'] = _slug
    _profile['experience'] = EXPERIENCE[_slug]
    _profile['focus_title'], _profile['focus'] = FOCUS[_slug]
