from fastapi import APIRouter, HTTPException, Header, Depends
from pydantic import BaseModel, Field
from typing import Optional
import database.db_manager as db
from utils.auth import get_current_user_id

router = APIRouter()

class FavoriteCreateSchema(BaseModel):
    type: str = Field(..., min_length=1, max_length=50)
    content: str = Field(..., min_length=1, max_length=5000)

@router.get("")
def get_favorites(user_id: int = Depends(get_current_user_id)):
    return db.get_favorites(user_id)

@router.post("")
def add_favorite(data: FavoriteCreateSchema, user_id: int = Depends(get_current_user_id)):
    if not data.content.strip():
        raise HTTPException(status_code=400, detail="Content cannot be empty.")
        
    fav_id = db.add_favorite(user_id, data.type.strip(), data.content.strip())
    return {
        "status": "success",
        "message": "Added to favorites successfully.",
        "favorite_id": fav_id
    }

@router.delete("/{id}")
def delete_favorite(id: int, user_id: int = Depends(get_current_user_id)):
    # Verify ownership
    conn = db.get_db_connection()
    fav = conn.execute("SELECT * FROM favorites WHERE id = ?", (id,)).fetchone()
    conn.close()
    
    if not fav:
        raise HTTPException(status_code=404, detail="Favorite item not found.")
    if fav['user_id'] != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to delete this favorite.")
        
    db.delete_favorite(id)
    return {"status": "success", "message": "Favorite item removed successfully."}
