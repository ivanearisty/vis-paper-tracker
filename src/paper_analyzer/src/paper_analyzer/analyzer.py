import os 
import time
import logging
import json
import random
from pathlib import Path
from typing import Optional
from pydantic import BaseModel
from dotenv import load_dotenv
import google.genai as genai
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class Paper(BaseModel):
    id: int
    title: str
    abstract: str
    authors: str

class Result(BaseModel):
    paper: Paper
    score: float

class PaperAnalyzer:
    def __init__(self, model_name: str = "gemini-2.5-flash", cache_file: Optional[str] = None, mock_mode: bool = False):
        self.model_name = model_name
        self.mock_mode = mock_mode
        
        api_key = os.getenv("GOOGLE_API_KEY")
        if not api_key and not mock_mode:
            raise ValueError("GOOGLE_API_KEY environment variable is required. Please set it or create a .env file with your API key.")
        
        if not mock_mode:
            self.client = genai.Client(api_key=api_key)
            if not self.client:
                raise ValueError("Failed to initialize Gemini client. Check your API key.")
        else:
            self.client = None
            logger.warning("Running in MOCK MODE - will generate random scores for testing")
        
        # Set up caching
        self.cache_file = Path(cache_file) if cache_file else Path("ml_scores_cache.json")
        self.cache = self._load_cache()
        
        # Retry configuration
        self.max_retries = 10
        self.base_delay = 1.0
        self.max_delay = 60.0
    
    def _load_cache(self) -> dict:
        """Load existing scores from cache file."""
        if self.cache_file.exists():
            try:
                with open(self.cache_file, 'r', encoding='utf-8') as f:
                    cache = json.load(f)
                    logger.info(f"Loaded {len(cache)} cached scores from {self.cache_file}")
                    return cache
            except Exception as e:
                logger.warning(f"Could not load cache file {self.cache_file}: {e}")
        return {}
    
    def _save_cache(self):
        """Save current cache to file."""
        try:
            with open(self.cache_file, 'w', encoding='utf-8') as f:
                json.dump(self.cache, f, indent=2, ensure_ascii=False)
            logger.debug(f"Cache saved to {self.cache_file}")
        except Exception as e:
            logger.error(f"Could not save cache to {self.cache_file}: {e}")
    
    def _get_cache_key(self, paper: Paper) -> str:
        """Generate a cache key for a paper."""
        return f"{paper.title}|{paper.authors}|{len(paper.abstract)}"

    def analyze_paper(self, paper: Paper) -> Result:
        """Rate a paper's relevance to Machine Learning with caching and retry logic.

            Args:
                A Paper.

            Returns:
                A Result with score from 0 to 1, or -1.0 for errors.
        """
        # Check cache first
        cache_key = self._get_cache_key(paper)
        if cache_key in self.cache:
            cached_score = self.cache[cache_key]
            logger.info(f"Using cached score {cached_score:.3f} for: {paper.title[:50]}...")
            return Result(paper=paper, score=cached_score)
        
        # Analyze with retry logic
        result = self._analyze_with_retry(paper)
        
        # Cache the result if successful
        if result.score >= 0:
            self.cache[cache_key] = result.score
            self._save_cache()
            logger.info(f"Analyzed and cached score {result.score:.3f} for: {paper.title[:50]}...")
        else:
            logger.warning(f"Failed to analyze paper: {paper.title[:50]}...")
        
        return result
    
    def _analyze_with_retry(self, paper: Paper) -> Result:
        """Analyze paper with exponential backoff retry logic."""
        # Mock
        if self.mock_mode:
            ml_keywords = ['machine learning', 'neural', 'deep learning', 'classification', 'regression', 
                          'clustering', 'supervised', 'unsupervised', 'feature', 'model', 'algorithm',
                          'prediction', 'training', 'validation', 'dataset', 'artificial intelligence']
            title_lower = paper.title.lower()
            abstract_lower = paper.abstract.lower()
            keyword_count = sum(1 for keyword in ml_keywords if keyword in title_lower or keyword in abstract_lower)
            base_score = min(keyword_count * 0.15, 0.8)
            random_factor = random.uniform(-0.1, 0.2)
            score = max(0.0, min(1.0, base_score + random_factor))
            return Result(paper=paper, score=score)
        
        if not self.client:
            logger.error("Client not initialized - cannot perform real analysis")
            return Result(paper=paper, score=-1.0)
            
        prompt = (
            f"Given the following paper title and abstract, rate its relevance to Machine Learning on a scale from 0 to 1.\n\n"
            f"Title: {paper.title}\n\n"
            f"Abstract: {paper.abstract}\n\n"
            f"Authors: {paper.authors}\n\n"
            f"Please respond with a JSON object containing the paper information and a score between 0 and 1."
        )
        
        for attempt in range(self.max_retries):
            try:
                response = self.client.models.generate_content(
                    model='gemini-2.0-flash-exp',
                    contents=prompt,
                    config={
                        'response_mime_type': 'application/json',
                        'response_schema': Result.model_json_schema(),
                    },
                )
                
                if response.candidates and len(response.candidates) > 0:
                    content = response.candidates[0].content
                    if content and hasattr(content, 'parts') and content.parts and len(content.parts) > 0:
                        response_text = content.parts[0].text
                        if response_text:
                            result_dict = json.loads(response_text)
                            result = Result(**result_dict)
                            logger.debug(f"Successfully analyzed paper on attempt {attempt + 1}")
                            return result
                
                logger.warning(f"Empty response on attempt {attempt + 1}, retrying...")
                
            except Exception as e:
                logger.warning(f"Attempt {attempt + 1} failed: {e}")
                
                if attempt < self.max_retries - 1:
                    delay = min(self.base_delay * (2 ** attempt), self.max_delay)
                    jitter = random.uniform(0.1, 0.3) * delay
                    total_delay = delay + jitter
                    
                    logger.info(f"Waiting {total_delay:.1f}s before retry {attempt + 2}/{self.max_retries}")
                    time.sleep(total_delay)
                else:
                    logger.error(f"All {self.max_retries} attempts failed for paper: {paper.title[:50]}...")
        
        return Result(paper=paper, score=-1.0)
        
if __name__ == "__main__":
    # Example usage
    analyzer = PaperAnalyzer()
    sample_paper = Paper(
        id=1,
        title="A Novel Approach to Machine Learning",
        abstract="This paper presents a novel approach to machine learning that improves accuracy.",
        authors="John Doe, Jane Smith"
    )
    result = analyzer.analyze_paper(sample_paper)
    print(f"Paper ID: {result.paper.id}, Score: {result.score}")