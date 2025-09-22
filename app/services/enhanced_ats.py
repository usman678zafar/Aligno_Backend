from typing import Dict, List, Tuple
import re
import spacy
from collections import Counter
import logging

logger = logging.getLogger(__name__)

# Load spaCy model for NLP (install with: python -m spacy download en_core_web_sm)
try:
    nlp = spacy.load("en_core_web_sm")
except:
    nlp = None
    logger.warning("spaCy model not loaded. Enhanced ATS features disabled.")

class EnhancedATSChecker:
    
    # ATS System specific parsers
    ATS_SYSTEMS = {
        'taleo': {
            'keywords_weight': 0.4,
            'format_weight': 0.3,
            'structure_weight': 0.3
        },
        'workday': {
            'keywords_weight': 0.35,
            'format_weight': 0.35,
            'structure_weight': 0.3
        },
        'greenhouse': {
            'keywords_weight': 0.45,
            'format_weight': 0.25,
            'structure_weight': 0.3
        },
        'general': {
            'keywords_weight': 0.4,
            'format_weight': 0.3,
            'structure_weight': 0.3
        }
    }
    
    REQUIRED_SECTIONS = [
        'contact', 'summary', 'experience', 'education', 'skills'
    ]
    
    PROBLEMATIC_ELEMENTS = {
        'tables': r'\|{2,}|[┌┐└┘├┤┬┴┼─│]',
        'special_chars': r'[◆▪●○■□▲△▼▽★☆♦♣♠♥]',
        'complex_formatting': r'[^\x00-\x7F]{3,}',
        'headers_footers': r'(page\s+\d+|confidential|references)',
        'images': r'(\.jpg|\.png|\.gif|\.bmp)',
    }
    
    def __init__(self):
        self.section_patterns = self._compile_section_patterns()
    
    def _compile_section_patterns(self) -> Dict[str, re.Pattern]:
        """Compile regex patterns for section detection"""
        return {
            'contact': re.compile(r'(contact|email|phone|address|linkedin)', re.I),
            'summary': re.compile(r'(summary|objective|profile|about)', re.I),
            'experience': re.compile(r'(experience|employment|work\s+history|professional)', re.I),
            'education': re.compile(r'(education|academic|qualification|degree)', re.I),
            'skills': re.compile(r'(skills|competencies|expertise|technologies)', re.I),
        }
    
    def comprehensive_check(
        self, 
        resume_text: str, 
        job_description: str,
        target_ats: str = 'general'
    ) -> Dict:
        """Perform comprehensive ATS compatibility check"""
        
        if target_ats not in self.ATS_SYSTEMS:
            target_ats = 'general'
        
        weights = self.ATS_SYSTEMS[target_ats]
        
        # Run all checks
        format_check = self.check_format_compatibility(resume_text)
        parsing_check = self.simulate_parsing(resume_text)
        keyword_analysis = self.analyze_keyword_density(resume_text, job_description)
        section_check = self.validate_sections(resume_text)
        date_check = self.check_date_formatting(resume_text)
        contact_check = self.verify_contact_info(resume_text)
        bullet_check = self.analyze_bullets(resume_text)
        
        # Calculate weighted score
        scores = {
            'format': format_check['score'],
            'parsing': parsing_check['score'],
            'keywords': keyword_analysis['score'],
            'sections': section_check['score'],
            'dates': date_check['score'],
            'contact': contact_check['score'],
            'bullets': bullet_check['score']
        }
        
        # Weighted average
        overall_score = (
            scores['keywords'] * weights['keywords_weight'] +
            scores['format'] * weights['format_weight'] +
            scores['sections'] * weights['structure_weight']
        )
        
        # Compile issues
        all_issues = []
        critical_issues = []
        
        for check_name, check_result in [
            ('format', format_check),
            ('parsing', parsing_check),
            ('keywords', keyword_analysis),
            ('sections', section_check),
            ('dates', date_check),
            ('contact', contact_check),
            ('bullets', bullet_check)
        ]:
            if 'issues' in check_result:
                all_issues.extend(check_result['issues'])
            if 'critical' in check_result and check_result['critical']:
                critical_issues.extend(check_result['critical'])
        
        return {
            'score': round(overall_score, 1),
            'passed': overall_score >= 70 and len(critical_issues) == 0,
            'details': scores,
            'issues': all_issues[:10],  # Top 10 issues
            'critical_issues': critical_issues,
            'recommendations': self.generate_recommendations(scores, all_issues),
            'ats_system': target_ats
        }
    
    def check_format_compatibility(self, resume_text: str) -> Dict:
        """Check for formatting issues that break ATS parsing"""
        issues = []
        score = 100
        
        for element_name, pattern in self.PROBLEMATIC_ELEMENTS.items():
            matches = re.findall(pattern, resume_text)
            if matches:
                count = len(matches)
                if element_name == 'tables':
                    issues.append(f"Table formatting detected ({count} instances)")
                    score -= min(20, count * 5)
                elif element_name == 'special_chars':
                    issues.append(f"Special characters that may not parse ({count} found)")
                    score -= min(15, count * 2)
                elif element_name == 'complex_formatting':
                    issues.append("Complex formatting detected")
                    score -= 10
        
        # Check text density
        lines = resume_text.split('\n')
        empty_lines = sum(1 for line in lines if not line.strip())
        if empty_lines > len(lines) * 0.3:
            issues.append("Too much whitespace (may indicate formatting issues)")
            score -= 10
        
        return {
            'score': max(0, score),
            'issues': issues,
            'critical': [i for i in issues if 'Table' in i]
        }
    
    def simulate_parsing(self, resume_text: str) -> Dict:
        """Simulate how ATS would parse the resume"""
        score = 100
        issues = []
        
        # Check if text is parseable
        words = resume_text.split()
        if len(words) < 100:
            issues.append("Resume too short - may not contain enough information")
            score -= 30
        
        # Check for section headers
        sections_found = []
        for section, pattern in self.section_patterns.items():
            if pattern.search(resume_text):
                sections_found.append(section)
        
        missing_sections = set(self.REQUIRED_SECTIONS) - set(sections_found)
        if missing_sections:
            issues.append(f"Missing sections: {', '.join(missing_sections)}")
            score -= len(missing_sections) * 10
        
        return {
            'score': max(0, score),
            'issues': issues,
            'sections_found': sections_found
        }
    
    def analyze_keyword_density(self, resume_text: str, job_description: str) -> Dict:
        """Analyze keyword matching and density"""
        if not job_description:
            return {'score': 50, 'issues': ['No job description provided']}
        
        # Extract important keywords from job description
        job_keywords = self.extract_keywords(job_description)
        resume_keywords = self.extract_keywords(resume_text)
        
        # Calculate matches
        matched_keywords = job_keywords & resume_keywords
        missing_keywords = job_keywords - resume_keywords
        
        match_rate = len(matched_keywords) / max(len(job_keywords), 1)
        score = match_rate * 100
        
        issues = []
        if match_rate < 0.3:
            issues.append(f"Low keyword match rate ({round(match_rate*100)}%)")
        
        if len(missing_keywords) > 5:
            top_missing = list(missing_keywords)[:5]
            issues.append(f"Missing key terms: {', '.join(top_missing)}")
        
        return {
            'score': round(score, 1),
            'matched': list(matched_keywords),
            'missing': list(missing_keywords),
            'match_rate': round(match_rate * 100, 1),
            'issues': issues
        }
    
    def extract_keywords(self, text: str) -> set:
        """Extract important keywords from text"""
        # Simple keyword extraction (enhance with NLP if available)
        text_lower = text.lower()
        
        # Remove common words
        stop_words = {
            'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
            'of', 'with', 'by', 'from', 'about', 'as', 'is', 'was', 'are', 'were'
        }
        
        # Extract words
        words = re.findall(r'\b[a-z]+\b', text_lower)
        keywords = {w for w in words if len(w) > 3 and w not in stop_words}
        
        # Extract technical terms (capitalized, acronyms)
        technical = re.findall(r'\b[A-Z][A-Z]+\b|\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b', text)
        keywords.update(t.lower() for t in technical)
        
        return keywords
    
    def validate_sections(self, resume_text: str) -> Dict:
        """Validate resume structure and sections"""
        score = 100
        issues = []
        
        lines = resume_text.split('\n')
        
        # Check section order (typical order)
        expected_order = ['contact', 'summary', 'experience', 'education', 'skills']
        found_positions = {}
        
        for i, line in enumerate(lines):
            line_lower = line.lower()
            for section in expected_order:
                if section in line_lower and section not in found_positions:
                    found_positions[section] = i
        
        # Check if sections are in reasonable order
        last_pos = -1
        for section in expected_order:
            if section in found_positions:
                if found_positions[section] < last_pos:
                    issues.append(f"Section '{section}' appears out of typical order")
                    score -= 5
                last_pos = found_positions[section]
        
        return {
            'score': max(0, score),
            'issues': issues,
            'section_order': found_positions
        }
    
    def check_date_formatting(self, resume_text: str) -> Dict:
        """Check date formatting consistency"""
        score = 100
        issues = []
        
        # Find all date patterns
        date_patterns = [
            (r'\b\d{1,2}/\d{1,2}/\d{2,4}\b', 'MM/DD/YYYY'),
            (r'\b\d{1,2}-\d{1,2}-\d{2,4}\b', 'MM-DD-YYYY'),
            (r'\b[A-Za-z]+ \d{4}\b', 'Month YYYY'),
            (r'\b\d{4}\b', 'YYYY only'),
        ]
        
        formats_found = []
        for pattern, format_name in date_patterns:
            if re.search(pattern, resume_text):
                formats_found.append(format_name)
        
        if len(formats_found) > 1:
            issues.append(f"Inconsistent date formats: {', '.join(formats_found)}")
            score -= 10
        
        return {
            'score': max(0, score),
            'issues': issues
        }
    
    def verify_contact_info(self, resume_text: str) -> Dict:
        """Verify contact information is present and parseable"""
        score = 100
        issues = []
        critical = []
        
        # Check for email
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        if not re.search(email_pattern, resume_text[:500]):  # Check in first 500 chars
            critical.append("Email address not found in header")
            score -= 30
        
        # Check for phone
        phone_pattern = r'[\+]?[(]?[0-9]{1,3}[)]?[-\s\.]?[(]?[0-9]{1,4}[)]?[-\s\.]?[0-9]{1,4}[-\s\.]?[0-9]{1,9}'
        if not re.search(phone_pattern, resume_text[:500]):
            issues.append("Phone number not found in header")
            score -= 20
        
        return {
            'score': max(0, score),
            'issues': issues,
            'critical': critical
        }
    
    def analyze_bullets(self, resume_text: str) -> Dict:
        """Analyze bullet points and action verbs"""
        score = 100
        issues = []
        
        # Check for bullet points
        bullet_patterns = [r'^[\*\-\•]\s', r'^\d+\.\s']
        lines = resume_text.split('\n')
        bullet_lines = 0
        
        for line in lines:
            if any(re.match(p, line.strip()) for p in bullet_patterns):
                bullet_lines += 1
        
        if bullet_lines < 5:
            issues.append("Few bullet points detected - use bullets for better parsing")
            score -= 15
        
        # Check for action verbs
        action_verbs = {
            'led', 'managed', 'developed', 'created', 'improved', 'implemented',
            'designed', 'analyzed', 'achieved', 'increased', 'decreased', 'built'
        }
        
        text_lower = resume_text.lower()
        action_verb_count = sum(1 for verb in action_verbs if verb in text_lower)
        
        if action_verb_count < 3:
            issues.append("Limited use of action verbs")
            score -= 10
        
        return {
            'score': max(0, score),
            'issues': issues,
            'bullet_count': bullet_lines,
            'action_verbs': action_verb_count
        }
    
    def generate_recommendations(self, scores: Dict, issues: List[str]) -> List[str]:
        """Generate specific recommendations based on analysis"""
        recommendations = []
        
        if scores.get('keywords', 0) < 60:
            recommendations.append("Add more keywords from the job description")
        
        if scores.get('format', 0) < 70:
            recommendations.append("Simplify formatting - avoid tables and special characters")
        
        if scores.get('sections', 0) < 80:
            recommendations.append("Ensure all standard sections are present and clearly labeled")
        
        if scores.get('contact', 0) < 100:
            recommendations.append("Place contact information prominently at the top")
        
        if scores.get('bullets', 0) < 80:
            recommendations.append("Use bullet points and action verbs for experience descriptions")
        
        return recommendations[:5]  # Return top 5 recommendations
