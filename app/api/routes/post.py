from fastapi import APIRouter, Depends

router = APIRouter(prefix="/post", tags=["Post"])

# Temporary local storage
posts = []

# Create a post
@router.post("/")
def create_post(post: dict):
    posts.append(post)
    return {"message": "Post created successfully"}

# Update a post
@router.put("/{post_id}")
def update_post(post_id: int, updated_post: dict):
    if post_id < len(posts):
        posts[post_id] = updated_post
        return {"message": "Post updated successfully"}
    else:
        return {"error": "Post not found"}

# Delete a post
@router.delete("/{post_id}")
def delete_post(post_id: int):
    if post_id < len(posts):
        del posts[post_id]
        return {"message": "Post deleted successfully"}
    else:
        return {"error": "Post not found"}