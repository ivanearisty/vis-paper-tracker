try:
    import matplotlib.pyplot as plt # noqa: F401
    import numpy as np
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False

from paper_data_generator.src.paper_data_generator.analyze_authors import load_paper_data

def to_numpy(data):
    data = load_paper_data()
    data = np.array(data) # pyright: ignore[reportPossiblyUnboundVariable]
    return data

