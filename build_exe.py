"""
Build script to compile MeetTime into a standalone Windows executable.
"""
import os
import sys
import subprocess
import shutil
import stat


def remove_readonly(func, path, exc_info):
    """Handle Windows read-only file removal during clean."""
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except Exception:
        pass


def build():
    print("=" * 60)
    print(" Compiling MeetTime Windows Executable with PyInstaller ")
    print("=" * 60)

    project_root = os.path.dirname(os.path.abspath(__file__))
    spec_file = os.path.join(project_root, "meettime.spec")

    if not os.path.exists(spec_file):
        print(f"Error: Spec file not found at {spec_file}")
        sys.exit(1)

    dist_build_dir = os.path.join(project_root, "dist_build")
    dist_final_dir = os.path.join(project_root, "dist")

    # Clean intermediate build artifacts
    for folder in ["build", "dist_build"]:
        p = os.path.join(project_root, folder)
        if os.path.exists(p):
            print(f"Cleaning previous {folder}/ folder...")
            try:
                shutil.rmtree(p, onerror=remove_readonly)
            except Exception as e:
                print(f"Notice: could not clear {folder}: {e}")

    # Run PyInstaller targeting dist_build to avoid OneDrive file locking on dist
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--distpath",
        dist_build_dir,
        spec_file
    ]
    print(f"Executing: {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=project_root)

    if result.returncode == 0:
        src_app = os.path.join(dist_build_dir, "MeetTime")
        dst_app = os.path.join(dist_final_dir, "MeetTime")
        os.makedirs(dst_app, exist_ok=True)

        print("\nSyncing compiled package to dist/MeetTime/...")
        for root, dirs, files in os.walk(src_app):
            rel_dir = os.path.relpath(root, src_app)
            target_dir = os.path.join(dst_app, rel_dir) if rel_dir != "." else dst_app
            os.makedirs(target_dir, exist_ok=True)
            for f in files:
                src_file = os.path.join(root, f)
                dst_file = os.path.join(target_dir, f)
                try:
                    shutil.copy2(src_file, dst_file)
                except PermissionError:
                    # On Windows, if a file is currently held/locked, renaming it to .old allows replacement
                    old_temp = dst_file + ".old"
                    try:
                        if os.path.exists(old_temp):
                            try:
                                os.remove(old_temp)
                            except Exception:
                                pass
                        os.rename(dst_file, old_temp)
                        shutil.copy2(src_file, dst_file)
                        print(f"Notice: replaced running/locked file via rename: {f}")
                    except Exception as e_rename:
                        print(f"Notice: skipped locked file (already present): {f} ({e_rename})")
                except Exception as e_copy:
                    print(f"Notice: copy warning on {f}: {e_copy}")

        exe_path = os.path.join(dst_app, "MeetTime.exe")
        print("\n" + "=" * 60)
        print(" BUILD SUCCEEDED!")
        print(f" Standalone Executable updated at: {exe_path}")
        print("=" * 60)
    else:
        print("\n" + "=" * 60)
        print(f" BUILD FAILED with exit code {result.returncode}")
        print("=" * 60)
        sys.exit(result.returncode)

if __name__ == "__main__":
    build()
