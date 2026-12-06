"""Invented, explicitly labelled demo data; verdicts are computed, not pre-recorded."""
from .models import Source
from .storage import now,uid
from .components import make_parser

TEXT='''AtlasNet: a synthetic citation audit example

Introduction

AtlasNet improves accuracy and reduces latency [1].

AtlasNet reduces latency [1]. AtlasNet improves accuracy [2].

BeaconNet improves calibration.

AtlasNet achieves 96% accuracy [3].

AtlasNet requires less memory [7].

Sparse routing reduces compute [9].

Methods

We evaluate AtlasNet on a synthetic benchmark.

References
[1] Demo Authors. Accuracy observations for AtlasNet. 2025. Synthetic fixture, not a real publication.
[2] Demo Authors. Latency observations for AtlasNet. 2025. Synthetic fixture, not a real publication.
[3] Demo Authors. Accuracy measurement for AtlasNet. 2025. Synthetic fixture, not a real publication.
[7] Demo Authors. Memory usage study. 2025. Synthetic fixture; source intentionally unavailable.
'''

def demo_project() -> dict:
    sources=[
        Source(id="src_demo_accuracy",title="Accuracy observations for AtlasNet (synthetic)",text="AtlasNet improves accuracy. The example compares synthetic systems, not real models.",ref_ids=["1"],year=2025,authors=["Demo Authors"],scope="full_text",origin="demo",synthetic=True),
        Source(id="src_demo_latency",title="Latency observations for AtlasNet (synthetic)",text="AtlasNet reduces latency. The observation is an invented workflow fixture.",ref_ids=["2"],year=2025,authors=["Demo Authors"],scope="full_text",origin="demo",synthetic=True),
        Source(id="src_demo_number",title="Accuracy measurement for AtlasNet (synthetic)",text="AtlasNet achieves 91% accuracy. This number is synthetic and is not a research result.",ref_ids=["3"],year=2025,scope="full_text",origin="demo",synthetic=True),
        Source(id="src_demo_calibration",title="Calibration observations for BeaconNet (synthetic)",text="BeaconNet improves calibration. This is an invented source for testing missing-citation recommendations.",year=2025,authors=["Demo Authors"],scope="full_text",origin="demo",synthetic=True),
        Source(id="src_demo_unrelated",title="Unrelated botanical observations (synthetic)",text="The synthetic plant grows in shaded environments. Its leaves have a smooth surface.",year=2025,scope="excerpt",origin="demo",synthetic=True)
    ]
    doc=make_parser().parse(TEXT,"AtlasNet: a synthetic citation audit example")
    return {"id":uid("project"),"title":"AtlasNet / demonstration","created":now(),"document":doc.model_dump(),"sources":[s.model_dump() for s in sources],"is_demo":True,"latest_audit_id":None,"revision":1}
