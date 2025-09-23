
from .src.importer import to_numpy
from ..paper_data_generator.src.paper_data_generator.analyze_authors import load_paper_data

def main():
    data = to_numpy(data=load_paper_data())
    print("Hello from paper-analyzer!")
    print(data)


if __name__ == "__main__":
    main()
