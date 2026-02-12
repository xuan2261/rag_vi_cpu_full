#!/usr/bin/env python3
"""
Update config with new context_length setting

NOTE: Run this script from project root directory:
    python scripts/update_config.py
"""
from core.app_config import AppConfigManager

def update_config():
    """Update config with new context_length"""
    
    print("🔧 UPDATING CONFIG")
    print("=" * 50)
    
    try:
        # Load config manager
        config_manager = AppConfigManager("app_config.json")
        
        # Update context_length
        old_context_length = config_manager.get_setting("context_length")
        print(f"📊 Current context_length: {old_context_length}")
        
        # Set new context_length
        success = config_manager.set_setting("context_length", 16384)
        
        if success:
            new_context_length = config_manager.get_setting("context_length")
            print(f"✅ Updated context_length: {new_context_length}")
            print("✅ Config updated successfully!")
            return True
        else:
            print("❌ Failed to update config")
            return False
            
    except Exception as e:
        print(f"❌ Error updating config: {e}")
        import traceback
        print(f"Traceback: {traceback.format_exc()}")
        return False

if __name__ == "__main__":
    success = update_config()
    exit(0 if success else 1)
