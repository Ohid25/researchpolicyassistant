"""
Enhanced report management system for the Policy Advisor Research Assistant.

This module provides centralized functionality for saving, versioning, and tracking
changes to policy research reports.
"""

import datetime
import json
import os
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple


class ReportManager:
    """Manages report saving, versioning, and update tracking."""
    
    def __init__(self, reports_dir: Path):
        """Initialize the report manager.
        
        Args:
            reports_dir: Directory where reports are stored
        """
        self.reports_dir = Path(reports_dir)
        self.reports_dir.mkdir(exist_ok=True)
        
        # Create subdirectories for better organization
        self.versions_dir = self.reports_dir / "versions"
        self.metadata_dir = self.reports_dir / "metadata"
        self.versions_dir.mkdir(exist_ok=True)
        self.metadata_dir.mkdir(exist_ok=True)
    
    def _sanitize_filename(self, text: str, max_length: int = 50) -> str:
        """Convert text to a safe filename.
        
        Args:
            text: The text to convert
            max_length: Maximum length for the filename part
            
        Returns:
            Safe filename string
        """
        # Remove special characters and replace with underscores
        sanitized = re.sub(r'[^a-zA-Z0-9\s\-_]', '', text)
        # Replace spaces with underscores
        sanitized = re.sub(r'\s+', '_', sanitized)
        # Remove multiple underscores
        sanitized = re.sub(r'_+', '_', sanitized)
        # Remove leading/trailing underscores
        sanitized = sanitized.strip('_')
        # Convert to lowercase
        sanitized = sanitized.lower()
        # Truncate if too long
        if len(sanitized) > max_length:
            sanitized = sanitized[:max_length].rstrip('_')
        
        return sanitized or "untitled"
    
    def _extract_report_title(self, content: str) -> str:
        """Extract a meaningful title from report content.
        
        Args:
            content: The report content
            
        Returns:
            Extracted or generated title
        """
        lines = content.strip().split('\n')
        
        for line in lines:
            line = line.strip()
            # Look for markdown headers
            if line.startswith('# '):
                title = line[2:].strip()
                # Remove common prefixes
                title = re.sub(r'^(Report:|Policy Research Report:|Analysis:|Study:)\s*', '', title, flags=re.IGNORECASE)
                return title
            
        # Fallback: look for first substantial line
        for line in lines:
            line = line.strip()
            if len(line) > 10 and not line.startswith('**') and not line.startswith('*'):
                return line[:100]
        
        return "Policy Research Report"
    
    def _generate_report_id(self, topic: str) -> str:
        """Generate a unique report ID.
        
        Args:
            topic: The report topic
            
        Returns:
            Unique report ID
        """
        base_name = self._sanitize_filename(topic)
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"{base_name}_{timestamp}"
    
    def save_new_report(
        self,
        content: str,
        topic: str,
        sources: Optional[List[Dict]] = None,
        metadata: Optional[Dict] = None
    ) -> Tuple[str, str]:
        """Save a new report with full metadata.
        
        Args:
            content: The report content
            topic: The report topic
            sources: List of sources used
            metadata: Additional metadata
            
        Returns:
            Tuple of (report_id, filepath)
        """
        timestamp = datetime.datetime.now()
        report_id = self._generate_report_id(topic)
        filename = f"{report_id}.md"
        filepath = self.reports_dir / filename
        
        # Extract title from content
        title = self._extract_report_title(content)
        
        # Create comprehensive metadata
        report_metadata = {
            "report_id": report_id,
            "title": title,
            "topic": topic,
            "created_at": timestamp.isoformat(),
            "last_modified": timestamp.isoformat(),
            "version": 1,
            "word_count": len(content.split()),
            "character_count": len(content),
            "sources": sources or [],
            "file_path": str(filepath),
            "change_history": [{
                "version": 1,
                "timestamp": timestamp.isoformat(),
                "change_type": "creation",
                "description": f"Initial report created on topic: {topic}",
                "word_count": len(content.split())
            }],
            **(metadata or {})
        }
        
        # Save the report content with header
        report_header = f"""# {title}

**Report ID:** {report_id}  
**Topic:** {topic}  
**Created:** {timestamp.strftime('%Y-%m-%d %H:%M:%S')}  
**Version:** 1  
**Word Count:** {len(content.split())} words

---

"""
        
        full_content = report_header + content
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(full_content)
        
        # Save metadata
        metadata_file = self.metadata_dir / f"{report_id}.json"
        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(report_metadata, f, indent=2, ensure_ascii=False)
        
        # Save version 1 in versions directory
        version_file = self.versions_dir / f"{report_id}_v1.md"
        with open(version_file, 'w', encoding='utf-8') as f:
            f.write(full_content)
        
        print(f"📄 Report saved: {filename}")
        print(f"📊 Metadata saved: {report_id}.json")
        
        return report_id, str(filepath)
    
    def update_report(
        self,
        report_id: str,
        updated_content: str,
        update_description: str,
        changed_sections: Optional[List[str]] = None
    ) -> Tuple[str, int]:
        """Update an existing report with change tracking.
        
        Args:
            report_id: The report ID to update
            updated_content: The new content
            update_description: Description of the changes made
            changed_sections: List of sections that were modified
            
        Returns:
            Tuple of (filepath, new_version_number)
        """
        metadata_file = self.metadata_dir / f"{report_id}.json"
        
        if not metadata_file.exists():
            raise FileNotFoundError(f"Report {report_id} not found")
        
        # Load existing metadata
        with open(metadata_file, 'r', encoding='utf-8') as f:
            metadata = json.load(f)
        
        # Increment version
        new_version = metadata['version'] + 1
        timestamp = datetime.datetime.now()
        
        # Update metadata
        metadata.update({
            "last_modified": timestamp.isoformat(),
            "version": new_version,
            "word_count": len(updated_content.split()),
            "character_count": len(updated_content),
        })
        
        # Add to change history
        change_record = {
            "version": new_version,
            "timestamp": timestamp.isoformat(),
            "change_type": "update",
            "description": update_description,
            "word_count": len(updated_content.split()),
            "changed_sections": changed_sections or []
        }
        metadata["change_history"].append(change_record)
        
        # Create updated content with header
        report_header = f"""# {metadata['title']}

**Report ID:** {report_id}  
**Topic:** {metadata['topic']}  
**Created:** {metadata['created_at'][:19].replace('T', ' ')}  
**Last Updated:** {timestamp.strftime('%Y-%m-%d %H:%M:%S')}  
**Version:** {new_version}  
**Word Count:** {len(updated_content.split())} words

## 🔄 Update History

"""
        
        # Add change history to header
        for i, change in enumerate(metadata["change_history"][-3:], 1):  # Last 3 changes
            change_time = change['timestamp'][:19].replace('T', ' ')
            report_header += f"**v{change['version']}** ({change_time}): {change['description']}  \n"
        
        if len(metadata["change_history"]) > 3:
            report_header += f"*...and {len(metadata['change_history']) - 3} earlier changes*\n"
        
        report_header += "\n---\n\n"
        
        # Process content to mark updated sections
        processed_content = self._mark_updated_sections(updated_content, changed_sections)
        full_content = report_header + processed_content
        
        # Save updated report
        main_file = Path(metadata['file_path'])
        with open(main_file, 'w', encoding='utf-8') as f:
            f.write(full_content)
        
        # Save version backup
        version_file = self.versions_dir / f"{report_id}_v{new_version}.md"
        with open(version_file, 'w', encoding='utf-8') as f:
            f.write(full_content)
        
        # Update metadata file
        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)
        
        print(f"📄 Report updated: {main_file.name} (v{new_version})")
        print(f"💾 Version backup: {version_file.name}")
        
        return str(main_file), new_version
    
    def _mark_updated_sections(self, content: str, changed_sections: Optional[List[str]] = None) -> str:
        """Mark updated sections in the content.
        
        Args:
            content: The report content
            changed_sections: List of section names that were updated
            
        Returns:
            Content with updated sections marked
        """
        if not changed_sections:
            return content
        
        lines = content.split('\n')
        processed_lines = []
        in_updated_section = False
        
        for line in lines:
            # Check if this line starts a section
            if line.startswith('#'):
                # Check if this section was updated
                section_title = line.strip('#').strip()
                if any(changed_sect.lower() in section_title.lower() for changed_sect in changed_sections):
                    in_updated_section = True
                    processed_lines.append(f"{line} 🔄 *[UPDATED]*")
                else:
                    in_updated_section = False
                    processed_lines.append(line)
            else:
                processed_lines.append(line)
        
        return '\n'.join(processed_lines)
    
    def get_report_info(self, report_id: str) -> Optional[Dict]:
        """Get report metadata and information.
        
        Args:
            report_id: The report ID
            
        Returns:
            Report metadata dictionary or None if not found
        """
        metadata_file = self.metadata_dir / f"{report_id}.json"
        
        if not metadata_file.exists():
            return None
        
        with open(metadata_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def list_reports(self, limit: int = 10) -> List[Dict]:
        """List recent reports with basic information.
        
        Args:
            limit: Maximum number of reports to return
            
        Returns:
            List of report information dictionaries
        """
        reports = []
        
        for metadata_file in self.metadata_dir.glob("*.json"):
            try:
                with open(metadata_file, 'r', encoding='utf-8') as f:
                    metadata = json.load(f)
                
                # Extract basic info
                report_info = {
                    "report_id": metadata.get("report_id"),
                    "title": metadata.get("title"),
                    "topic": metadata.get("topic"),
                    "created_at": metadata.get("created_at"),
                    "last_modified": metadata.get("last_modified"),
                    "version": metadata.get("version", 1),
                    "word_count": metadata.get("word_count", 0)
                }
                reports.append(report_info)
            
            except (json.JSONDecodeError, KeyError) as e:
                print(f"Warning: Could not read metadata from {metadata_file}: {e}")
                continue
        
        # Sort by last modified (most recent first)
        reports.sort(key=lambda x: x.get("last_modified", ""), reverse=True)
        
        return reports[:limit]
    
    def find_report_by_topic(self, topic_keywords: str) -> Optional[str]:
        """Find a report by topic keywords.
        
        Args:
            topic_keywords: Keywords to search for in topics
            
        Returns:
            Report ID if found, None otherwise
        """
        keywords = topic_keywords.lower().split()
        
        for metadata_file in self.metadata_dir.glob("*.json"):
            try:
                with open(metadata_file, 'r', encoding='utf-8') as f:
                    metadata = json.load(f)
                
                topic = metadata.get("topic", "").lower()
                title = metadata.get("title", "").lower()
                
                # Check if any keyword matches topic or title
                if any(keyword in topic or keyword in title for keyword in keywords):
                    return metadata.get("report_id")
            
            except (json.JSONDecodeError, KeyError):
                continue
        
        return None